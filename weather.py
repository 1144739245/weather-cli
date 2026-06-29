#!/usr/bin/env python3
"""
命令行天气查询工具
使用 wttr.in 免费 API
"""

import json
import sys
import os
from datetime import datetime
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
import requests
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import print as rprint
import argparse


@dataclass
class WeatherRecord:
    """天气查询记录"""
    city: str
    query_time: str
    temperature: str
    humidity: str
    condition: str
    wind_speed: str


class WeatherCLI:
    """天气查询命令行工具"""
    
    def __init__(self, history_file: str = "history.json"):
        self.console = Console()
        self.history_file = history_file
        self.history = self.load_history()
        self.base_url = "https://wttr.in"
    
    def load_history(self) -> list:
        """加载历史记录"""
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []
    
    def save_history(self):
        """保存历史记录"""
        try:
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
        except IOError as e:
            self.console.print(f"[red]保存历史记录失败: {e}[/red]")
    
    def add_history(self, record: WeatherRecord):
        """添加一条历史记录"""
        self.history.append(asdict(record))
        # 只保留最近的100条
        if len(self.history) > 100:
            self.history = self.history[-100:]
        self.save_history()
    
    def get_weather(self, city: str, days: int = 1) -> Optional[Dict[str, Any]]:
        """获取天气数据"""
        try:
            # wttr.in API: 支持中文城市名
            url = f"{self.base_url}/{city}?format=j1&lang=zh&days={days}"
            
            with self.console.status(f"[bold green]正在查询 {city} 的天气...[/bold green]"):
                response = requests.get(url, timeout=10)
                response.raise_for_status()
                
            data = response.json()
            
            # 检查是否有错误
            if "error" in data:
                self.console.print(f"[red]错误: {data['error']}[/red]")
                return None
            
            return data
            
        except requests.exceptions.Timeout:
            self.console.print("[red]请求超时，请检查网络连接[/red]")
        except requests.exceptions.ConnectionError:
            self.console.print("[red]网络连接失败，请检查网络[/red]")
        except requests.exceptions.HTTPError as e:
            self.console.print(f"[red]HTTP错误: {e}[/red]")
        except json.JSONDecodeError:
            self.console.print("[red]解析天气数据失败[/red]")
        except Exception as e:
            self.console.print(f"[red]未知错误: {e}[/red]")
        return None
    
    def parse_weather_data(self, data: Dict[str, Any], city: str) -> Optional[WeatherRecord]:
        """解析天气数据"""
        try:
            current = data.get("current_condition", [{}])[0]
            nearest = data.get("nearest_area", [{}])[0]
            
            # 获取温度（摄氏度）
            temp_c = current.get("temp_C", "N/A")
            humidity = current.get("humidity", "N/A")
            condition = current.get("weatherDesc", [{}])[0].get("value", "N/A")
            wind_speed = current.get("windspeedKmph", "N/A")
            
            # 实际城市名（优先使用API返回的）
            actual_city = nearest.get("areaName", [{}])[0].get("value", city)
            
            return WeatherRecord(
                city=actual_city,
                query_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                temperature=f"{temp_c}°C",
                humidity=f"{humidity}%",
                condition=condition,
                wind_speed=f"{wind_speed} km/h"
            )
            
        except (IndexError, KeyError) as e:
            self.console.print(f"[red]解析数据失败: {e}[/red]")
            return None
    
    def display_weather(self, record: WeatherRecord):
        """显示天气信息（美化输出）"""
        # 创建主面板
        content = Text()
        content.append(f"🌍 城市: ", style="bold cyan")
        content.append(f"{record.city}\n", style="bold yellow")
        
        content.append(f"🕐 时间: ", style="bold cyan")
        content.append(f"{record.query_time}\n", style="white")
        
        content.append(f"🌡️  温度: ", style="bold cyan")
        content.append(f"{record.temperature}\n", style="bold red")
        
        content.append(f"💧 湿度: ", style="bold cyan")
        content.append(f"{record.humidity}\n", style="bold blue")
        
        content.append(f"☁️  天气: ", style="bold cyan")
        content.append(f"{record.condition}\n", style="bold green")
        
        content.append(f"💨 风速: ", style="bold cyan")
        content.append(f"{record.wind_speed}", style="bold magenta")
        
        panel = Panel(
            content,
            title="[bold white]☀️  实时天气  ☀️[/bold white]",
            border_style="bright_blue",
            padding=(1, 2)
        )
        
        self.console.print(panel)
    
    def display_forecast(self, data: Dict[str, Any], days: int):
        """显示多日预报（使用Table）"""
        try:
            forecast_data = data.get("weather", [])
            if not forecast_data:
                self.console.print("[yellow]没有预报数据[/yellow]")
                return
            
            # 创建表格
            table = Table(title=f"📅 {days}日天气预报", style="bright_blue")
            table.add_column("日期", style="cyan", no_wrap=True)
            table.add_column("天气", style="green")
            table.add_column("最高温", style="red")
            table.add_column("最低温", style="blue")
            table.add_column("降雨概率", style="yellow")
            table.add_column("湿度", style="magenta")
            
            # 添加数据（限制天数）
            for day in forecast_data[:days]:
                date = day.get("date", "N/A")
                desc = day.get("hourly", [{}])[0].get("weatherDesc", [{}])[0].get("value", "N/A")
                temp_max = day.get("maxtempC", "N/A")
                temp_min = day.get("mintempC", "N/A")
                chance_rain = day.get("hourly", [{}])[0].get("chanceofrain", "N/A")
                humidity = day.get("hourly", [{}])[0].get("humidity", "N/A")
                
                table.add_row(
                    date,
                    desc,
                    f"{temp_max}°C",
                    f"{temp_min}°C",
                    f"{chance_rain}%",
                    f"{humidity}%"
                )
            
            self.console.print(table)
            
        except (IndexError, KeyError) as e:
            self.console.print(f"[red]显示预报失败: {e}[/red]")
    
    def show_history(self, limit: int = 10):
        """显示历史记录"""
        if not self.history:
            self.console.print("[yellow]暂无查询历史[/yellow]")
            return
        
        table = Table(title="📜 查询历史", style="bright_blue")
        table.add_column("#", style="dim")
        table.add_column("城市", style="cyan")
        table.add_column("时间", style="white")
        table.add_column("温度", style="red")
        table.add_column("湿度", style="blue")
        table.add_column("天气", style="green")
        
        # 显示最近的记录
        for i, record in enumerate(self.history[-limit:][::-1], 1):
            table.add_row(
                str(i),
                record.get("city", "N/A"),
                record.get("query_time", "N/A"),
                record.get("temperature", "N/A"),
                record.get("humidity", "N/A"),
                record.get("condition", "N/A")
            )
        
        self.console.print(table)
    
    def run(self, city: str, days: int = 1, show_history_flag: bool = False):
        """运行主程序"""
        if show_history_flag:
            self.show_history()
            return
        
        if not city:
            self.console.print("[red]请指定城市名称[/red]")
            return
        
        # 获取天气数据
        data = self.get_weather(city, days)
        if not data:
            return
        
        # 解析当前天气
        record = self.parse_weather_data(data, city)
        if record:
            self.display_weather(record)
            self.add_history(record)
            
            # 如果是多日预报，显示预报表格
            if days > 1:
                self.display_forecast(data, days)
        
        # 显示提示
        self.console.print(f"\n[dim]💡 提示: 使用 --history 查看查询历史[/dim]")


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description="🌤️  命令行天气查询工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python weather.py 北京              # 查询北京实时天气
  python weather.py --city 上海       # 查询上海实时天气
  python weather.py --city 深圳 --days 3  # 查询深圳3日预报
  python weather.py --history         # 查看查询历史
        """
    )
    
    parser.add_argument(
        "city",
        nargs="?",
        help="城市名称（如：北京、上海）"
    )
    
    parser.add_argument(
        "--city",
        dest="city_opt",
        help="城市名称（另一种写法）"
    )
    
    parser.add_argument(
        "-d", "--days",
        type=int,
        default=1,
        choices=range(1, 6),
        help="预报天数（1-5天），默认为1"
    )
    
    parser.add_argument(
        "--history",
        action="store_true",
        help="显示查询历史"
    )
    
    args = parser.parse_args()
    
    # 确定城市名
    city = args.city or args.city_opt
    
    # 创建并运行工具
    cli = WeatherCLI()
    cli.run(city, args.days, args.history)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n👋 再见！")
        sys.exit(0)