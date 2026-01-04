#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hyperliquid 资金费率查询脚本
支持两种查询方式：
1. 通过币种查询公开的历史资金费率（无需地址）
2. 通过地址查询特定地址的资金费率历史（可筛选币种）
"""

import requests
import pandas as pd
from datetime import datetime, timedelta
import sys
from typing import List, Dict, Optional
import json


class HyperliquidFundingRate:
    """Hyperliquid 资金费率查询类"""
    
    BASE_URL = "https://api.hyperliquid.xyz"
    
    def __init__(self, proxy: Optional[str] = None):
        """
        初始化
        
        Args:
            proxy: 代理设置，格式如 'http://127.0.0.1:7890' 或 None（使用系统代理）
        """
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json'
        })
        if proxy:
            self.session.proxies = {
                'http': proxy,
                'https': proxy
            }
    
    def get_coin_funding_history(
        self, 
        coin: str, 
        days: int,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> List[Dict]:
        """
        通过币种查询公开的历史资金费率（无需地址）
        
        Args:
            coin: 币种代码，如 'BTC', 'ETH', 'GRIFFAIN'
            days: 查询天数
            start_time: 开始时间（可选）
            end_time: 结束时间（可选，默认当前时间）
        
        Returns:
            资金费率历史记录列表
        """
        url = f"{self.BASE_URL}/info"
        
        # 设置时间范围
        if end_time is None:
            end_time = datetime.utcnow()
        if start_time is None:
            start_time = end_time - timedelta(days=days)
        
        start_timestamp = int(start_time.timestamp() * 1000)
        end_timestamp = int(end_time.timestamp() * 1000)
        
        print(f"正在查询 {coin} 从 {start_time.strftime('%Y-%m-%d %H:%M:%S')} UTC 到 {end_time.strftime('%Y-%m-%d %H:%M:%S')} UTC 的资金费率...")
        print()
        
        try:
            # 使用公开的 fundingHistory API
            payload = {
                "type": "fundingHistory",
                "coin": coin,
                "startTime": start_timestamp,
                "endTime": end_timestamp
            }
            
            response = self.session.post(url, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            if isinstance(data, list) and len(data) > 0:
                print(f"  成功获取 {len(data)} 条历史记录")
                # 转换为标准格式
                formatted_data = []
                for record in data:
                    formatted_data.append({
                        'time': record.get('time', 0),
                        'fundingRate': float(record.get('fundingRate', 0)),
                        'premium': float(record.get('premium', 0)),
                        'coin': record.get('coin', coin)
                    })
                return formatted_data
            else:
                print(f"  API 返回空数据，可能该时间段内没有记录")
                return []
                
        except requests.exceptions.RequestException as e:
            print(f"  错误: API请求失败 - {e}")
            raise Exception(f"API请求失败: {e}")
    
    def get_user_funding_history(self, address: str, coin: Optional[str] = None) -> List[Dict]:
        """获取用户地址的资金费率历史"""
        url = f"{self.BASE_URL}/info"
        payload = {
            "type": "userFunding",
            "user": address
        }
        
        if coin:
            payload["coin"] = coin
        
        try:
            response = self.session.post(url, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            return data if isinstance(data, list) else []
        except requests.exceptions.RequestException as e:
            raise Exception(f"API请求失败: {e}")
    
    def get_funding_rates_by_address(
        self, 
        address: str,
        days: int,
        coin: Optional[str] = None
    ) -> List[Dict]:
        """
        通过地址获取历史资金费率
        
        Args:
            address: 钱包地址
            days: 查询天数
            coin: 币种（可选，如 'BTC', 'ETH'）
        
        Returns:
            资金费率历史记录列表
        """
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=days)
        
        print(f"正在查询地址 {address[:10]}... 的资金费率...")
        if coin:
            print(f"币种: {coin}")
        print(f"查询时间范围: 最近 {days} 天")
        print()
        
        try:
            # 获取用户资金费率历史
            funding_data = self.get_user_funding_history(address, coin)
            
            if not funding_data:
                print("  注意: API返回空数据")
                return []
            
            if not isinstance(funding_data, list):
                print(f"  注意: API返回的数据类型不是列表: {type(funding_data)}")
                if isinstance(funding_data, dict):
                    print(f"  返回的字典键: {list(funding_data.keys())}")
                    # 尝试从字典中提取列表
                    for key in ['data', 'funding', 'history', 'records']:
                        if key in funding_data and isinstance(funding_data[key], list):
                            funding_data = funding_data[key]
                            break
                else:
                    return []
            
            # 过滤时间范围内的数据
            filtered_data = []
            start_timestamp = int(start_time.timestamp() * 1000)
            end_timestamp = int(end_time.timestamp() * 1000)
            
            for record in funding_data:
                # 根据实际API返回的数据结构调整
                record_time = record.get('time', record.get('timestamp', record.get('timeMs', record.get('ts', 0))))
                
                if isinstance(record_time, str):
                    try:
                        dt = datetime.fromisoformat(record_time.replace('Z', '+00:00'))
                        record_time = int(dt.timestamp() * 1000)
                    except:
                        try:
                            dt = datetime.strptime(record_time, '%Y-%m-%d %H:%M:%S')
                            record_time = int(dt.timestamp() * 1000)
                        except:
                            continue
                
                # 如果时间戳是秒级，转换为毫秒
                if record_time > 0 and record_time < 10000000000:
                    record_time = record_time * 1000
                
                # 如果在时间范围内，或者时间戳为0（可能是累计数据）
                if record_time == 0 or (start_timestamp <= record_time <= end_timestamp):
                    filtered_data.append(record)
            
            print(f"  共获取 {len(filtered_data)} 条记录")
            return filtered_data if filtered_data else funding_data
            
        except Exception as e:
            print(f"  错误: {e}")
            return []
    
    def calculate_statistics(self, funding_rates: List[Dict], symbol: str) -> Dict:
        """
        计算统计信息，包括年化费率
        
        Args:
            funding_rates: 资金费率历史记录列表
            symbol: 标识（币种或地址）
        
        Returns:
            统计信息字典
        """
        if not funding_rates:
            return {}
        
        # 解析数据
        records = []
        for record in funding_rates:
            # 优先获取 fundingRate（资金费率百分比）
            rate = None
            time = None
            coin = ''
            
            # 尝试获取时间
            for key in ['time', 'timestamp', 'timeMs', 'ts', 'date', 'fundingTime', 'timeS']:
                if key in record:
                    time = record[key]
                    break
            
            # 检查是否是公开 API 格式
            if 'fundingRate' in record:
                rate = record['fundingRate']
                coin = record.get('coin', '')
            # 否则检查是否是地址查询格式（delta结构）
            elif 'delta' in record and isinstance(record['delta'], dict):
                delta = record['delta']
                
                # 优先获取 fundingRate
                if 'fundingRate' in delta:
                    funding_rate = delta['fundingRate']
                    if isinstance(funding_rate, str):
                        try:
                            rate = float(funding_rate)
                        except:
                            rate = None
                    elif isinstance(funding_rate, (int, float)):
                        rate = float(funding_rate)
                
                # 如果没有 fundingRate，再尝试获取 USDC 金额（作为备用）
                if rate is None and 'usdc' in delta:
                    usdc_value = delta['usdc']
                    if isinstance(usdc_value, str):
                        try:
                            rate = float(usdc_value)
                        except:
                            rate = None
                    elif isinstance(usdc_value, (int, float)):
                        rate = float(usdc_value)
                
                # 获取币种
                if 'coin' in delta:
                    coin = str(delta['coin'])
            else:
                # 尝试直接从记录获取
                for key in ['funding', 'rate', 'fundingRate', 'fee', 'fundingFee', 'premium']:
                    if key in record:
                        value = record[key]
                        if isinstance(value, str):
                            try:
                                rate = float(value)
                                break
                            except:
                                continue
                        elif isinstance(value, (int, float)):
                            rate = float(value)
                            break
            
            # 转换费率
            if rate is not None:
                if isinstance(rate, str):
                    try:
                        rate = float(rate)
                    except:
                        rate = None
                elif isinstance(rate, (int, float)):
                    rate = float(rate)
                else:
                    rate = None
            
            # 转换时间
            if time is not None:
                if isinstance(time, str):
                    try:
                        dt = datetime.fromisoformat(time.replace('Z', '+00:00'))
                        time = int(dt.timestamp() * 1000)
                    except:
                        try:
                            dt = datetime.strptime(time, '%Y-%m-%d %H:%M:%S')
                            time = int(dt.timestamp() * 1000)
                        except:
                            time = None
                elif isinstance(time, (int, float)):
                    time = int(time)
                    if time > 0 and time < 10000000000:  # 秒级时间戳
                        time = time * 1000
                else:
                    time = None
            
            # 如果找到了有效的费率或时间，添加到记录
            if rate is not None or time is not None:
                records.append({
                    'rate': float(rate) if rate is not None else 0,
                    'time': time if time is not None else 0,
                    'coin': coin,
                    'raw': record
                })
        
        if not records:
            return {}
        
        df = pd.DataFrame(records)
        df['datetime'] = pd.to_datetime(df['time'], unit='ms', errors='coerce')
        df = df.dropna(subset=['datetime'])
        df['date'] = df['datetime'].dt.date
        df['rate'] = df['rate'].astype(float)
        
        # Hyperliquid 资金费率每8小时结算一次，每天3次
        daily_rates = df.groupby('date')['rate'].sum()
        
        # 计算平均每日费率
        avg_daily_rate = daily_rates.mean()
        
        # 计算年化费率
        annualized_rate = avg_daily_rate * 365
        
        # 计算统计信息
        stats = {
            'total_records': len(df),
            'days': len(daily_rates),
            'avg_funding_rate': df['rate'].mean(),  # 平均每次费率
            'avg_daily_rate': avg_daily_rate,  # 平均每日费率总和
            'annualized_rate': annualized_rate,  # 年化费率
            'max_rate': df['rate'].max(),
            'min_rate': df['rate'].min(),
            'std_rate': df['rate'].std(),
            'first_date': df['datetime'].min(),
            'last_date': df['datetime'].max(),
        }
        
        return stats
    
    def calculate_daily_breakdown(self, funding_rates: List[Dict], is_address_query: bool = False) -> Dict:
        """
        按自然天数分组计算每天的累计资金费率或金额
        
        Args:
            funding_rates: 资金费率历史记录列表
            is_address_query: 是否是地址查询（True=显示金额，False=显示费率）
        
        Returns:
            按天分组的统计信息字典
        """
        if not funding_rates:
            return {}
        
        # 解析数据
        records = []
        for record in funding_rates:
            value = None  # 可能是费率或金额
            time = None
            coin = ''
            
            # 检查是否是公开 API 格式（币种查询，返回费率）
            if 'fundingRate' in record:
                value = record['fundingRate']
                coin = record.get('coin', '')
                time = record.get('time', 0)
            # 地址查询格式（delta结构）
            elif 'delta' in record and isinstance(record['delta'], dict):
                delta = record['delta']
                
                # 地址查询：优先获取 USDC 金额（绝对值）
                if is_address_query and 'usdc' in delta:
                    usdc_value = delta['usdc']
                    if isinstance(usdc_value, str):
                        try:
                            value = float(usdc_value)
                        except:
                            value = None
                    elif isinstance(usdc_value, (int, float)):
                        value = float(usdc_value)
                # 如果不是地址查询或没有 usdc，获取 fundingRate（费率）
                elif 'fundingRate' in delta:
                    funding_rate = delta['fundingRate']
                    if isinstance(funding_rate, str):
                        try:
                            value = float(funding_rate)
                        except:
                            value = None
                    elif isinstance(funding_rate, (int, float)):
                        value = float(funding_rate)
                
                if 'coin' in delta:
                    coin = str(delta['coin'])
                
                time = record.get('time', 0)
            
            # 转换值（费率或金额）
            if isinstance(value, str):
                try:
                    value = float(value)
                except:
                    continue
            elif not isinstance(value, (int, float)):
                continue
            
            # 转换时间
            if isinstance(time, (int, float)) and time > 0:
                if time < 10000000000:
                    time = int(time * 1000)
                
                records.append({
                    'value': float(value),  # 统一使用 value 字段
                    'time': time,
                    'coin': coin
                })
        
        if not records:
            return {}
        
        # 转换为DataFrame
        df = pd.DataFrame(records)
        df['datetime'] = pd.to_datetime(df['time'], unit='ms', errors='coerce')
        df = df.dropna(subset=['datetime'])
        df['date'] = df['datetime'].dt.date
        df['value'] = df['value'].astype(float)
        
        # 按日期和币种分组
        daily_stats = {}
        for date in sorted(df['date'].unique()):
            day_data = df[df['date'] == date]
            daily_total = day_data['value'].sum()
            daily_count = len(day_data)
            
            # 按币种统计
            coin_stats = {}
            for coin in day_data['coin'].unique():
                coin_data = day_data[day_data['coin'] == coin]
                coin_stats[coin] = {
                    'total': coin_data['value'].sum(),
                    'count': len(coin_data),
                    'avg': coin_data['value'].mean(),
                    'max': coin_data['value'].max(),
                    'min': coin_data['value'].min()
                }
            
            daily_stats[date] = {
                'total': daily_total,
                'count': daily_count,
                'coins': coin_stats,
                'records': day_data.to_dict('records'),
                'is_address_query': is_address_query  # 标记查询类型
            }
        
        return daily_stats
    
    def print_daily_breakdown(self, symbol: str, daily_stats: Dict, filter_coin: Optional[str] = None, is_address_query: bool = False):
        """按天打印详细统计信息"""
        if not daily_stats:
            print("\n无法获取按天分组的数据")
            return
        
        # 判断显示单位
        is_address_query = daily_stats.get(list(daily_stats.keys())[0], {}).get('is_address_query', is_address_query)
        unit_label = "USDT" if is_address_query else "费率"
        value_format = "{:.8f} USDT" if is_address_query else "{:.8f} ({:.6f}%)"
        
        print("\n" + "="*80)
        if is_address_query:
            print(f"地址: {symbol}")
        else:
            print(f"币种: {symbol}")
        if filter_coin:
            print(f"筛选币种: {filter_coin}")
        print("="*80)
        
        total_all_days = 0
        for date in sorted(daily_stats.keys()):
            stats = daily_stats[date]
            
            # 如果指定了币种筛选，只计算该币种的值
            if filter_coin:
                if filter_coin in stats['coins']:
                    coin_data = stats['coins'][filter_coin]
                    coin_total = coin_data['total']
                    coin_avg = coin_data['avg']
                    coin_max = coin_data['max']
                    coin_min = coin_data['min']
                    coin_count = coin_data['count']
                    total_all_days += coin_total
                    
                    print(f"\n日期: {date}")
                    print("-"*80)
                    if is_address_query:
                        print(f"当日累计资金费收益 ({filter_coin}): {coin_total:.8f} USDT")
                        print(f"当日平均资金费收益: {coin_avg:.8f} USDT")
                        print(f"当日最高收益: {coin_max:.8f} USDT")
                        print(f"当日最低收益: {coin_min:.8f} USDT")
                    else:
                        print(f"当日累计资金费率 ({filter_coin}): {coin_total:.8f} ({coin_total*100:.6f}%)")
                        print(f"当日平均资金费率: {coin_avg:.8f} ({coin_avg*100:.6f}%)")
                        print(f"当日最高费率: {coin_max:.8f} ({coin_max*100:.6f}%)")
                        print(f"当日最低费率: {coin_min:.8f} ({coin_min*100:.6f}%)")
                    print(f"记录条数: {coin_count} 条（每8小时一次）")
                    print()
            else:
                total_all_days += stats['total']
                
                print(f"\n日期: {date}")
                print("-"*80)
                if is_address_query:
                    print(f"当日累计资金费收益: {stats['total']:.8f} USDT")
                else:
                    print(f"当日累计资金费率: {stats['total']:.8f} ({stats['total']*100:.6f}%)")
                print(f"记录条数: {stats['count']} 条")
                
                # 如果有币种分类
                if stats['coins']:
                    print(f"\n按币种分类:")
                    for coin, coin_data in sorted(stats['coins'].items()):
                        if coin:
                            if is_address_query:
                                print(f"  {coin}: {coin_data['total']:.8f} USDT ({coin_data['count']}条)")
                            else:
                                print(f"  {coin}: {coin_data['total']:.8f} ({coin_data['total']*100:.6f}%) ({coin_data['count']}条)")
                
                print()
        
        print("="*80)
        if filter_coin:
            if is_address_query:
                print(f"总计 ({len(daily_stats)} 天) - {filter_coin}: {total_all_days:.8f} USDT")
                print(f"日均收益 ({filter_coin}): {total_all_days/len(daily_stats):.8f} USDT")
            else:
                print(f"总计 ({len(daily_stats)} 天) - {filter_coin}:")
                print(f"  累计资金费率: {total_all_days:.8f} ({total_all_days*100:.6f}%)")
                print(f"  日均资金费率总和: {total_all_days/len(daily_stats):.8f} ({(total_all_days/len(daily_stats))*100:.6f}%)")
                print(f"  年化费率估算: {(total_all_days/len(daily_stats))*365:.6f} ({(total_all_days/len(daily_stats))*365*100:.4f}%)")
        else:
            if is_address_query:
                print(f"总计 ({len(daily_stats)} 天): {total_all_days:.8f} USDT")
                print(f"日均收益: {total_all_days/len(daily_stats):.8f} USDT")
            else:
                print(f"总计 ({len(daily_stats)} 天):")
                print(f"  累计资金费率: {total_all_days:.8f} ({total_all_days*100:.6f}%)")
                print(f"  日均资金费率总和: {total_all_days/len(daily_stats):.8f} ({(total_all_days/len(daily_stats))*100:.6f}%)")
                print(f"  年化费率估算: {(total_all_days/len(daily_stats))*365:.6f} ({(total_all_days/len(daily_stats))*365*100:.4f}%)")
        print("="*80)
    
    def print_statistics(self, symbol: str, stats: Dict):
        """打印统计信息"""
        if not stats:
            print("\n无法计算统计信息，可能API返回的数据格式不同")
            return
        
        print("\n" + "="*60)
        print(f"标识: {symbol}")
        print("="*60)
        print(f"统计期间: {stats['first_date'].strftime('%Y-%m-%d %H:%M:%S')} UTC 至 {stats['last_date'].strftime('%Y-%m-%d %H:%M:%S')} UTC")
        print(f"数据天数: {stats['days']} 天")
        print(f"总记录数: {stats['total_records']} 条（每8小时一次）")
        print("-"*60)
        print(f"平均每8小时费率: {stats['avg_funding_rate']:.8f} ({stats['avg_funding_rate']*100:.6f}%)")
        print(f"平均每日费率总和: {stats['avg_daily_rate']:.8f} ({stats['avg_daily_rate']*100:.6f}%)")
        print(f"年化费率: {stats['annualized_rate']:.8f} ({stats['annualized_rate']*100:.4f}%)")
        print(f"最高费率: {stats['max_rate']:.8f} ({stats['max_rate']*100:.6f}%)")
        print(f"最低费率: {stats['min_rate']:.8f} ({stats['min_rate']*100:.6f}%)")
        if not pd.isna(stats['std_rate']):
            print(f"费率标准差: {stats['std_rate']:.8f} ({stats['std_rate']*100:.6f}%)")
        print("="*60)


def main():
    """主函数 - 交互式输入"""
    print("="*60)
    print("Hyperliquid 资金费率查询工具")
    print("="*60)
    print()
    print("支持两种查询方式：")
    print("1. 按币种查询公开的历史资金费率（无需地址）")
    print("2. 按地址查询特定地址的资金费率历史（可筛选币种）")
    print()
    
    # 选择查询方式
    while True:
        query_type = input("请选择查询方式 (1-按币种, 2-按地址, 默认1): ").strip()
        if not query_type:
            query_type = '1'
        if query_type in ['1', '2']:
            break
        print("请输入 1 或 2")
    
    # 创建查询实例
    hyperliquid = HyperliquidFundingRate()
    
    try:
        if query_type == '1':
            # 方式1: 按币种查询
            while True:
                coin = input("请输入币种代码（如 BTC, ETH, GRIFFAIN）: ").strip().upper()
                if coin:
                    break
                print("币种代码不能为空，请重新输入。")
            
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
            
            # 获取历史数据
            funding_rates = hyperliquid.get_coin_funding_history(coin=coin, days=days)
            
            if not funding_rates:
                print(f"\n未获取到 {coin} 的资金费率数据")
                print("可能的原因：")
                print("1. 币种代码不正确")
                print("2. 该时间段内没有数据")
                sys.exit(1)
            
            # 计算按天分组的统计信息（币种查询，显示费率）
            daily_stats = hyperliquid.calculate_daily_breakdown(funding_rates, is_address_query=False)
            
            # 打印按天分组的详细统计
            hyperliquid.print_daily_breakdown(coin, daily_stats, is_address_query=False)
            
            # 计算总体统计信息
            stats = hyperliquid.calculate_statistics(funding_rates, coin)
            
            # 打印总体统计信息
            if stats:
                hyperliquid.print_statistics(coin, stats)
        
        else:
            # 方式2: 按地址查询
            while True:
                address = input("请输入钱包地址: ").strip()
                if address:
                    if address.startswith('0x') and len(address) == 42:
                        break
                    elif len(address) >= 26:
                        break
                    else:
                        print("地址格式不正确，请重新输入（应该是以0x开头的42位地址或其他有效格式）")
                else:
                    print("地址不能为空，请重新输入。")
            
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
            
            coin = input("请输入币种代码（可选，如 BTC, ETH, HYPE，直接回车查询所有币种）: ").strip().upper()
            if not coin:
                coin = None
            else:
                print(f"  将筛选显示币种: {coin}")
            
            print()
            
            # 获取历史数据
            funding_rates = hyperliquid.get_funding_rates_by_address(
                address=address,
                days=days,
                coin=coin
            )
            
            if not funding_rates:
                print(f"\n未获取到地址 {address} 的资金费率数据")
                print("可能的原因：")
                print("1. 地址在该时间段内没有交易记录")
                print("2. API返回的数据格式不同")
                print("3. 需要检查地址格式是否正确")
                sys.exit(1)
            
            # 计算按天分组的统计信息（地址查询，显示金额）
            daily_stats = hyperliquid.calculate_daily_breakdown(funding_rates, is_address_query=True)
            
            # 打印按天分组的详细统计
            hyperliquid.print_daily_breakdown(address, daily_stats, filter_coin=coin, is_address_query=True)
            
            # 计算总体统计信息
            stats = hyperliquid.calculate_statistics(funding_rates, address)
            
            # 打印总体统计信息
            if stats:
                hyperliquid.print_statistics(address, stats)
        
    except Exception as e:
        print(f"\n错误: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
