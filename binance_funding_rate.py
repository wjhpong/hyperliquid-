#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
币安合约历史费率查询脚本
支持查询指定交易对的历史资金费率，并计算年化费率
"""

import requests
import pandas as pd
from datetime import datetime, timedelta
import sys
from typing import List, Dict, Optional


class BinanceFundingRate:
    """币安资金费率查询类"""
    
    BASE_URL = "https://fapi.binance.com/fapi/v1"
    
    def __init__(self):
        self.session = requests.Session()
    
    def get_funding_rate_history(
        self, 
        symbol: str, 
        days: int,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> List[Dict]:
        """
        获取历史资金费率
        
        Args:
            symbol: 交易对符号，如 'BTCUSDT'
            days: 查询天数
            start_time: 开始时间（可选）
            end_time: 结束时间（可选，默认当前时间）
        
        Returns:
            资金费率历史记录列表
        """
        url = f"{self.BASE_URL}/fundingRate"
        
        # 设置时间范围
        if end_time is None:
            end_time = datetime.utcnow()
        if start_time is None:
            start_time = end_time - timedelta(days=days)
        
        start_timestamp = int(start_time.timestamp() * 1000)
        end_timestamp = int(end_time.timestamp() * 1000)
        
        all_data = []
        current_start = start_timestamp
        
        print(f"正在查询 {symbol} 从 {start_time.strftime('%Y-%m-%d %H:%M:%S')} UTC 到 {end_time.strftime('%Y-%m-%d %H:%M:%S')} UTC 的资金费率...")
        
        # 币安API每次最多返回1000条记录，需要分批获取
        while current_start < end_timestamp:
            params = {
                'symbol': symbol,
                'startTime': current_start,
                'endTime': end_timestamp,
                'limit': 1000
            }
            
            try:
                response = self.session.get(url, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()
                
                if not data:
                    break
                
                all_data.extend(data)
                
                # 如果返回的数据少于1000条，说明已经获取完所有数据
                if len(data) < 1000:
                    break
                
                # 更新起始时间，使用最后一条记录的时间
                current_start = data[-1]['fundingTime'] + 1
                
                print(f"  已获取 {len(all_data)} 条记录...", end='\r')
                
            except requests.exceptions.RequestException as e:
                print(f"\n错误: API请求失败 - {e}")
                sys.exit(1)
        
        print(f"\n  共获取 {len(all_data)} 条记录")
        return all_data
    
    def calculate_statistics(self, funding_rates: List[Dict]) -> Dict:
        """
        计算统计信息，包括年化费率
        
        Args:
            funding_rates: 资金费率历史记录列表
        
        Returns:
            统计信息字典
        """
        if not funding_rates:
            return {}
        
        df = pd.DataFrame(funding_rates)
        
        # 转换数据类型
        df['fundingRate'] = df['fundingRate'].astype(float)
        df['fundingTime'] = pd.to_datetime(df['fundingTime'], unit='ms')
        df['markPrice'] = df['markPrice'].astype(float)
        
        # 按日期分组计算每日费率总和（每天3次费率，每8小时一次）
        df['date'] = df['fundingTime'].dt.date
        daily_rates = df.groupby('date')['fundingRate'].sum()
        
        # 计算平均每日费率
        avg_daily_rate = daily_rates.mean()
        
        # 计算年化费率（每天3次，每次8小时，一年365天）
        # 年化费率 = 平均每日费率总和 * 365
        annualized_rate = avg_daily_rate * 365
        
        # 计算平均每8小时费率
        avg_funding_rate = df['fundingRate'].mean()
        
        # 计算最大和最小费率
        max_rate = df['fundingRate'].max()
        min_rate = df['fundingRate'].min()
        
        # 计算费率的标准差
        std_rate = df['fundingRate'].std()
        
        # 统计信息
        stats = {
            'total_records': len(df),
            'days': len(daily_rates),
            'avg_funding_rate': avg_funding_rate,  # 平均每8小时费率
            'avg_daily_rate': avg_daily_rate,  # 平均每日费率总和
            'annualized_rate': annualized_rate,  # 年化费率
            'max_rate': max_rate,
            'min_rate': min_rate,
            'std_rate': std_rate,
            'first_date': df['fundingTime'].min(),
            'last_date': df['fundingTime'].max(),
        }
        
        return stats
    
    def print_statistics(self, symbol: str, stats: Dict):
        """打印统计信息"""
        print("\n" + "="*60)
        print(f"交易对: {symbol}")
        print("="*60)
        print(f"统计期间: {stats['first_date'].strftime('%Y-%m-%d %H:%M:%S')} UTC 至 {stats['last_date'].strftime('%Y-%m-%d %H:%M:%S')} UTC")
        print(f"数据天数: {stats['days']} 天")
        print(f"总记录数: {stats['total_records']} 条（每8小时一次）")
        print("-"*60)
        print(f"平均每8小时费率: {stats['avg_funding_rate']:.6f} ({stats['avg_funding_rate']*100:.6f}%)")
        print(f"平均每日费率总和: {stats['avg_daily_rate']:.6f} ({stats['avg_daily_rate']*100:.6f}%)")
        print(f"年化费率: {stats['annualized_rate']:.6f} ({stats['annualized_rate']*100:.4f}%)")
        print(f"最高费率: {stats['max_rate']:.6f} ({stats['max_rate']*100:.6f}%)")
        print(f"最低费率: {stats['min_rate']:.6f} ({stats['min_rate']*100:.6f}%)")
        print(f"费率标准差: {stats['std_rate']:.6f} ({stats['std_rate']*100:.6f}%)")
        print("="*60)
    
def main():
    """主函数 - 交互式输入"""
    print("="*60)
    print("币安合约历史费率查询工具")
    print("="*60)
    print()
    
    # 输入交易对
    while True:
        symbol = input("请输入交易对代码（如 BTCUSDT, ETHUSDT）: ").strip().upper()
        if symbol:
            # 确保格式正确（通常是币种+USDT）
            if not symbol.endswith('USDT') and not symbol.endswith('BUSD'):
                symbol = symbol + 'USDT'
            break
        print("交易对代码不能为空，请重新输入。")
    
    # 输入查询天数
    while True:
        try:
            days_input = input("请输入需要查询的天数（默认30天，直接回车使用默认值）: ").strip()
            if not days_input:
                days = 30
            else:
                days = int(days_input)
                if days <= 0:
                    print("天数必须大于0，请重新输入。")
                    continue
            break
        except ValueError:
            print("请输入有效的数字。")
    
    print()
    print(f"正在查询 {symbol} 最近 {days} 天的资金费率...")
    print()
    
    # 创建查询实例
    binance = BinanceFundingRate()
    
    # 获取历史数据
    try:
        funding_rates = binance.get_funding_rate_history(
            symbol=symbol,
            days=days
        )
        
        if not funding_rates:
            print(f"\n错误: 未获取到 {symbol} 的资金费率数据，请检查交易对符号是否正确")
            sys.exit(1)
        
        # 计算统计信息
        stats = binance.calculate_statistics(funding_rates)
        
        # 打印统计信息
        binance.print_statistics(symbol, stats)
        
    except Exception as e:
        print(f"\n错误: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()

