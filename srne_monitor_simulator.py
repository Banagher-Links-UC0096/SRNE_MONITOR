"""
SRNE 蓄電池監視 - シミュレーターモード
実際のハードウェアがない場合のテスト用
SRNEハイブリッドインバーターのシミュレーション
"""

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from datetime import datetime
from collections import deque
import threading
import math
import numpy as np
import os
from pathlib import Path

from srne_battery_controller import SRNEBatteryData

# 日本語フォント設定
plt.rcParams['font.sans-serif'] = ['MS Gothic', 'Yu Gothic', 'Hiragino Sans']
plt.rcParams['axes.unicode_minus'] = False


class SimulatedSRNEController:
    """SRNE ハイブリッドインバーター シミュレーター"""
    
    def __init__(self):
        self.is_connected = False
        self.time_counter = 0
        
    def connect(self):
        self.is_connected = True
        self.time_counter = 0
        return True
        
    def disconnect(self):
        self.is_connected = False
        
    def read_battery_data(self) -> SRNEBatteryData:
        """SRNE システムのシミュレーション データを生成"""
        if not self.is_connected:
            return None
            
        self.time_counter += 1
        
        # ===== バッテリー部分 =====
        # バッテリー電圧（48V系、40～50Vの範囲）
        battery_voltage = 48.0 + 2.0 * math.sin(self.time_counter * 0.02)
        
        # バッテリー電流（充放電サイクル）
        # 朝：充電、昼間：放電（負荷供給）、夕方：充電
        cycle_time = (self.time_counter % 300) / 300.0  # 0～1の周期
        
        if cycle_time < 0.2:  # 朝：充電
            battery_current = 30 + 10 * math.sin(self.time_counter * 0.05)
        elif cycle_time < 0.7:  # 昼間：放電
            battery_current = -40 - 15 * math.sin(self.time_counter * 0.03)
        else:  # 夕方～夜：充電
            battery_current = 25 + 8 * math.sin(self.time_counter * 0.04)
        
        # ノイズ追加
        battery_current += np.random.normal(0, 1)
        
        # SOC（充電状態）- 電流を積分して計算
        base_soc = 60
        if cycle_time < 0.2:
            soc = base_soc + cycle_time * 10
        elif cycle_time < 0.7:
            soc = base_soc + 2 - (cycle_time - 0.2) * 8
        else:
            soc = base_soc - 4 + (cycle_time - 0.7) * 20
        
        soc = max(10, min(95, soc))  # 10%～95% の範囲
        
        # 充電電力
        charge_power = max(0, battery_voltage * battery_current)
        
        # 充電状態（シミュレーション）
        if battery_current > 5:  # 充電中
            if charge_power < 300:
                charge_state = "定電圧(CV)充電"
            else:
                charge_state = "定電流(CC)充電"
        elif battery_current < -5:  # 放電中
            charge_state = "浮遊充電"  # 放電時
        else:
            charge_state = "未充電"
        
        # ===== PV パネル部分 =====
        # 日照パターン（朝7時→15時にピーク→夜19時に落ちる）
        # time_counter は 30秒周期で約10時間分を表現
        solar_cycle = (self.time_counter % 360) / 360.0  # 0～1
        
        # 太陽高度シミュレーション（朝6:00～18:00）
        if solar_cycle < 0.083:  # 6:00前
            solar_intensity = 0
        elif solar_cycle < 0.5:  # 6:00～12:00（上昇）
            solar_intensity = (solar_cycle - 0.083) / (0.5 - 0.083)
        elif solar_cycle < 0.917:  # 12:00～18:00（下降）
            solar_intensity = (0.917 - solar_cycle) / (0.917 - 0.5)
        else:  # 18:00以降
            solar_intensity = 0
        
        # PV電圧・電流（最大600W パネル）
        pv_max_voltage = 120.0  # DC 側
        pv_max_current = 10.0
        pv_max_power = 600.0
        
        pv_voltage = pv_max_voltage * (0.3 + 0.7 * solar_intensity) + np.random.normal(0, 0.5)
        pv_current = pv_max_current * solar_intensity * (0.8 + 0.2 * math.sin(self.time_counter * 0.02)) + np.random.normal(0, 0.1)
        pv_power = pv_voltage * pv_current
        pv_power = max(0, pv_power)
        
        # ===== グリッド情報 =====
        grid_voltage = 220.0 + 5.0 * math.sin(self.time_counter * 0.1)
        grid_frequency = 50.0 + 0.1 * math.sin(self.time_counter * 0.05)
        
        # グリッド電流（PV から充電している時間帯）
        if solar_intensity > 0.3:
            grid_current = 2.0 + 1.0 * math.sin(self.time_counter * 0.03)
        else:
            grid_current = -3.0 - 1.0 * math.sin(self.time_counter * 0.02)
        
        # ===== インバーター出力 =====
        inverter_voltage = 220.0 + 3.0 * math.sin(self.time_counter * 0.1)
        inverter_frequency = grid_frequency
        
        # 負荷パターン（朝・昼間・夜で異なる）
        if cycle_time < 0.1:  # 朝：低負荷
            base_load = 100
        elif cycle_time < 0.4:  # 午前：中程度の負荷
            base_load = 300
        elif cycle_time < 0.6:  # 昼間：高負荷（クーラーなど）
            base_load = 500
        elif cycle_time < 0.85:  # 夕方：中程度
            base_load = 250
        else:  # 夜：低負荷（待機状態など）
            base_load = 50
        
        inverter_power = base_load + 100 * math.sin(self.time_counter * 0.04) + np.random.normal(0, 20)
        inverter_power = max(0, inverter_power)
        
        inverter_current = inverter_power / inverter_voltage if inverter_voltage > 0 else 0
        
        # ===== 温度 =====
        # DC温度（インバーター内部）
        temp_dc = 35.0 + 10.0 * math.sin(self.time_counter * 0.01) + np.random.normal(0, 0.5)
        
        # AC温度
        temp_ac = 30.0 + 8.0 * math.sin(self.time_counter * 0.015) + np.random.normal(0, 0.5)
        
        # トランス温度
        temp_tr = 32.0 + 12.0 * math.sin(self.time_counter * 0.008) + np.random.normal(0, 0.5)
        
        # ===== 機器状態 =====
        # PV 電力がある場合は「混合出力」、ない場合は「インバーター出力」
        if solar_intensity > 0.2:
            machine_state = "混合出力"
        elif inverter_power > 10:
            machine_state = "インバーター出力"
        else:
            machine_state = "待機"
        
        # 負荷率
        load_ratio = min(100, (inverter_power / 1000) * 100)
        
        return SRNEBatteryData(
            timestamp=datetime.now().isoformat(),
            battery_voltage=battery_voltage,
            battery_current=battery_current,
            battery_soc=soc,
            battery_power=charge_power,
            charge_state=charge_state,
            pv_voltage=pv_voltage,
            pv_current=pv_current,
            pv_power=pv_power,
            grid_voltage=grid_voltage,
            grid_current=grid_current,
            grid_frequency=grid_frequency,
            inverter_voltage=inverter_voltage,
            inverter_current=inverter_current,
            inverter_frequency=inverter_frequency,
            inverter_power=inverter_power,
            temp_dc=temp_dc,
            temp_ac=temp_ac,
            temp_tr=temp_tr,
            machine_state=machine_state,
            load_ratio=load_ratio
        )


class CSVLogger:
    """CSV ログ記録"""
    
    def __init__(self, log_file_path: str):
        self.log_file_path = Path(log_file_path)
        self.file_handle = None
        self.csv_writer = None
        self._open_file()
        
    def _open_file(self):
        try:
            self.log_file_path.parent.mkdir(parents=True, exist_ok=True)
            self.file_handle = open(
                self.log_file_path, 'a', newline='', encoding='utf-8'
            )
            import csv
            self.csv_writer = csv.writer(self.file_handle)
            
            if self.log_file_path.stat().st_size == 0:
                self._write_header()
                
        except Exception as e:
            print(f"ログファイルオープンエラー: {e}")
            
    def _write_header(self):
        try:
            headers = [
                'Timestamp', 'Battery Voltage', 'Battery Current', 'Battery SOC',
                'Battery Power', 'Charge State', 'PV Voltage', 'PV Current', 'PV Power',
                'Grid Voltage', 'Grid Current', 'Grid Frequency',
                'Inverter Voltage', 'Inverter Current', 'Inverter Frequency', 'Inverter Power',
                'DC Temp', 'AC Temp', 'Transformer Temp', 'Machine State', 'Load Ratio'
            ]
            self.csv_writer.writerow(headers)
            self.file_handle.flush()
        except Exception as e:
            print(f"ヘッダー書き込みエラー: {e}")
            
    def log_data(self, data: SRNEBatteryData):
        if not self.csv_writer:
            return
            
        try:
            row = [
                data.timestamp, data.battery_voltage, data.battery_current, data.battery_soc,
                data.battery_power, data.charge_state, data.pv_voltage, data.pv_current, data.pv_power,
                data.grid_voltage, data.grid_current, data.grid_frequency,
                data.inverter_voltage, data.inverter_current, data.inverter_frequency, data.inverter_power,
                data.temp_dc, data.temp_ac, data.temp_tr, data.machine_state, data.load_ratio
            ]
            self.csv_writer.writerow(row)
            self.file_handle.flush()
        except Exception as e:
            print(f"データ記録エラー: {e}")
            
    def close(self):
        if self.file_handle:
            self.file_handle.close()


class SRNEMonitorSimulator:
    """SRNE 蓄電池監視 GUI (シミュレーターモード)"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("SRNE 蓄電池監視システム V1.0 (シミュレーターモード)")
        self.root.geometry("1400x800")
        
        self.controller = SimulatedSRNEController()
        self.csv_logger = None
        self.is_running = False
        self.data_history = {
            'timestamp': deque(maxlen=300),
            'battery_voltage': deque(maxlen=300),
            'battery_current': deque(maxlen=300),
            'battery_soc': deque(maxlen=300),
            'battery_power': deque(maxlen=300),
            'pv_voltage': deque(maxlen=300),
            'pv_power': deque(maxlen=300),
            'inverter_power': deque(maxlen=300),
            'inverter_voltage': deque(maxlen=300),
            'temp_dc': deque(maxlen=300),
        }
        
        self.config = {
            'log_dir': 'C:\\Users\\papa\\Documents\\python\\srne_logs'
        }
        
        self.setup_ui()
        
    def setup_ui(self):
        """UI 初期化"""
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.tab_monitor = ttk.Frame(self.notebook)
        self.tab_pv = ttk.Frame(self.notebook)
        self.tab_grid = ttk.Frame(self.notebook)
        self.tab_graph = ttk.Frame(self.notebook)
        self.tab_settings = ttk.Frame(self.notebook)
        
        self.notebook.add(self.tab_monitor, text="バッテリー監視")
        self.notebook.add(self.tab_pv, text="PV入力")
        self.notebook.add(self.tab_grid, text="グリッド情報")
        self.notebook.add(self.tab_graph, text="グラフ表示")
        self.notebook.add(self.tab_settings, text="設定")
        
        self.setup_monitor_tab()
        self.setup_pv_tab()
        self.setup_grid_tab()
        self.setup_graph_tab()
        self.setup_settings_tab()
        
    def setup_monitor_tab(self):
        """バッテリー監視タブ"""
        frame_connection = ttk.LabelFrame(self.tab_monitor, text="接続状態", padding=10)
        frame_connection.pack(fill=tk.X, padx=5, pady=5)
        
        self.label_status = tk.Label(
            frame_connection, text="未接続", font=("Arial", 14, "bold"), fg="red"
        )
        self.label_status.pack(side=tk.LEFT, padx=20)
        
        self.btn_connect = tk.Button(
            frame_connection, text="接続", command=self.connect_device, width=15, height=2
        )
        self.btn_connect.pack(side=tk.LEFT, padx=10)
        
        self.btn_disconnect = tk.Button(
            frame_connection, text="切断", command=self.disconnect_device,
            width=15, height=2, state=tk.DISABLED
        )
        self.btn_disconnect.pack(side=tk.LEFT, padx=10)
        
        frame_battery = ttk.LabelFrame(self.tab_monitor, text="バッテリー情報", padding=15)
        frame_battery.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(frame_battery, text="バッテリー電圧:", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky=tk.W, pady=10
        )
        self.label_battery_voltage = tk.Label(
            frame_battery, text="-- V", font=("Arial", 24, "bold"), fg="blue"
        )
        self.label_battery_voltage.grid(row=0, column=1, sticky=tk.W, padx=20)
        
        ttk.Label(frame_battery, text="バッテリー電流:", font=("Arial", 12, "bold")).grid(
            row=1, column=0, sticky=tk.W, pady=10
        )
        self.label_battery_current = tk.Label(
            frame_battery, text="-- A", font=("Arial", 24, "bold"), fg="green"
        )
        self.label_battery_current.grid(row=1, column=1, sticky=tk.W, padx=20)
        
        ttk.Label(frame_battery, text="SOC:", font=("Arial", 12, "bold")).grid(
            row=0, column=2, sticky=tk.W, pady=10
        )
        self.label_soc = tk.Label(
            frame_battery, text="-- %", font=("Arial", 24, "bold"), fg="orange"
        )
        self.label_soc.grid(row=0, column=3, sticky=tk.W, padx=20)
        
        ttk.Label(frame_battery, text="充電電力:", font=("Arial", 12, "bold")).grid(
            row=1, column=2, sticky=tk.W, pady=10
        )
        self.label_battery_power = tk.Label(
            frame_battery, text="-- W", font=("Arial", 24, "bold"), fg="purple"
        )
        self.label_battery_power.grid(row=1, column=3, sticky=tk.W, padx=20)
        
        ttk.Label(frame_battery, text="充電状態:", font=("Arial", 12, "bold")).grid(
            row=2, column=0, sticky=tk.W, pady=10
        )
        self.label_charge_state = tk.Label(
            frame_battery, text="--", font=("Arial", 14), fg="black"
        )
        self.label_charge_state.grid(row=2, column=1, columnspan=3, sticky=tk.W, padx=20)
        
        ttk.Label(frame_battery, text="機器状態:", font=("Arial", 12, "bold")).grid(
            row=3, column=0, sticky=tk.W, pady=10
        )
        self.label_machine_state = tk.Label(
            frame_battery, text="--", font=("Arial", 14), fg="black"
        )
        self.label_machine_state.grid(row=3, column=1, columnspan=3, sticky=tk.W, padx=20)
        
        ttk.Label(frame_battery, text="DC温度:", font=("Arial", 12, "bold")).grid(
            row=4, column=0, sticky=tk.W, pady=10
        )
        self.label_temp_dc = tk.Label(
            frame_battery, text="-- °C", font=("Arial", 14), fg="red"
        )
        self.label_temp_dc.grid(row=4, column=1, sticky=tk.W, padx=20)
        
    def setup_pv_tab(self):
        """PV入力タブ"""
        frame_pv = ttk.LabelFrame(self.tab_pv, text="PV パネル情報", padding=15)
        frame_pv.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(frame_pv, text="PV電圧:", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky=tk.W, pady=10
        )
        self.label_pv_voltage = tk.Label(frame_pv, text="-- V", font=("Arial", 20, "bold"), fg="blue")
        self.label_pv_voltage.grid(row=0, column=1, sticky=tk.W, padx=20)
        
        ttk.Label(frame_pv, text="PV電流:", font=("Arial", 12, "bold")).grid(
            row=1, column=0, sticky=tk.W, pady=10
        )
        self.label_pv_current = tk.Label(frame_pv, text="-- A", font=("Arial", 20, "bold"), fg="green")
        self.label_pv_current.grid(row=1, column=1, sticky=tk.W, padx=20)
        
        ttk.Label(frame_pv, text="PV電力:", font=("Arial", 12, "bold")).grid(
            row=0, column=2, sticky=tk.W, pady=10
        )
        self.label_pv_power = tk.Label(frame_pv, text="-- W", font=("Arial", 20, "bold"), fg="orange")
        self.label_pv_power.grid(row=0, column=3, sticky=tk.W, padx=20)
        
    def setup_grid_tab(self):
        """グリッド情報タブ"""
        frame_grid = ttk.LabelFrame(self.tab_grid, text="グリッド・インバーター情報", padding=15)
        frame_grid.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(frame_grid, text="グリッド電圧:", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky=tk.W, pady=10
        )
        self.label_grid_voltage = tk.Label(frame_grid, text="-- V", font=("Arial", 18, "bold"), fg="blue")
        self.label_grid_voltage.grid(row=0, column=1, sticky=tk.W, padx=20)
        
        ttk.Label(frame_grid, text="グリッド周波数:", font=("Arial", 12, "bold")).grid(
            row=0, column=2, sticky=tk.W, pady=10
        )
        self.label_grid_freq = tk.Label(frame_grid, text="-- Hz", font=("Arial", 18, "bold"), fg="blue")
        self.label_grid_freq.grid(row=0, column=3, sticky=tk.W, padx=20)
        
        ttk.Label(frame_grid, text="出力電圧:", font=("Arial", 12, "bold")).grid(
            row=1, column=0, sticky=tk.W, pady=10
        )
        self.label_inverter_voltage = tk.Label(frame_grid, text="-- V", font=("Arial", 18, "bold"), fg="green")
        self.label_inverter_voltage.grid(row=1, column=1, sticky=tk.W, padx=20)
        
        ttk.Label(frame_grid, text="出力電力:", font=("Arial", 12, "bold")).grid(
            row=1, column=2, sticky=tk.W, pady=10
        )
        self.label_inverter_power = tk.Label(frame_grid, text="-- W", font=("Arial", 18, "bold"), fg="green")
        self.label_inverter_power.grid(row=1, column=3, sticky=tk.W, padx=20)
        
        ttk.Label(frame_grid, text="負荷率:", font=("Arial", 12, "bold")).grid(
            row=2, column=0, sticky=tk.W, pady=10
        )
        self.label_load_ratio = tk.Label(frame_grid, text="-- %", font=("Arial", 18, "bold"), fg="red")
        self.label_load_ratio.grid(row=2, column=1, sticky=tk.W, padx=20)
        
    def setup_graph_tab(self):
        """グラフ表示タブ"""
        frame_graph_select = ttk.Frame(self.tab_graph)
        frame_graph_select.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(frame_graph_select, text="グラフ選択:").pack(side=tk.LEFT, padx=5)
        
        self.graph_var = tk.StringVar(value="battery")
        ttk.Radiobutton(
            frame_graph_select, text="バッテリー", variable=self.graph_var,
            value="battery", command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Radiobutton(
            frame_graph_select, text="PV", variable=self.graph_var,
            value="pv", command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Radiobutton(
            frame_graph_select, text="出力", variable=self.graph_var,
            value="output", command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Radiobutton(
            frame_graph_select, text="温度", variable=self.graph_var,
            value="temperature", command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        frame_graph = ttk.Frame(self.tab_graph)
        frame_graph.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.fig = Figure(figsize=(12, 5), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=frame_graph)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
    def setup_settings_tab(self):
        """設定タブ"""
        frame_settings = ttk.LabelFrame(self.tab_settings, text="ログ設定", padding=15)
        frame_settings.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(frame_settings, text="ログ保存先:").grid(row=0, column=0, sticky=tk.W, pady=10)
        self.entry_log_dir = ttk.Entry(frame_settings, width=40)
        self.entry_log_dir.insert(0, self.config['log_dir'])
        self.entry_log_dir.grid(row=0, column=1, sticky=tk.W, padx=10)
        
        ttk.Button(
            frame_settings, text="参照",
            command=self.select_log_dir
        ).grid(row=0, column=2, padx=5)
        
        frame_buttons = ttk.Frame(frame_settings)
        frame_buttons.grid(row=1, column=0, columnspan=3, pady=20)
        
        ttk.Button(
            frame_buttons, text="設定を保存",
            command=self.save_settings
        ).pack(side=tk.LEFT, padx=10)
        
    def connect_device(self):
        """接続"""
        try:
            if self.controller.connect():
                self.is_running = True
                self.label_status.config(text="接続中 (シミュレーター)", fg="green")
                self.btn_connect.config(state=tk.DISABLED)
                self.btn_disconnect.config(state=tk.NORMAL)
                
                log_dir = Path(self.config['log_dir'])
                log_dir.mkdir(parents=True, exist_ok=True)
                log_file = log_dir / f"srne_sim_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                self.csv_logger = CSVLogger(str(log_file))
                
                self.thread = threading.Thread(
                    target=self.communication_loop, daemon=True
                )
                self.thread.start()
                
                messagebox.showinfo("成功", "シミュレーターに接続しました\n\nリアルタイムでシステムをシミュレートしています")
        except Exception as e:
            messagebox.showerror("エラー", f"接続エラー: {str(e)}")
            
    def disconnect_device(self):
        """切断"""
        self.is_running = False
        self.controller.disconnect()
        if self.csv_logger:
            self.csv_logger.close()
        self.label_status.config(text="未接続", fg="red")
        self.btn_connect.config(state=tk.NORMAL)
        self.btn_disconnect.config(state=tk.DISABLED)
        
    def communication_loop(self):
        """通信ループ"""
        import time
        while self.is_running:
            try:
                data = self.controller.read_battery_data()
                if data:
                    self.update_display(data)
                    if self.csv_logger:
                        self.csv_logger.log_data(data)
            except Exception as e:
                print(f"エラー: {e}")
                
            time.sleep(0.5)
            
    def update_display(self, data: SRNEBatteryData):
        """画面更新"""
        self.data_history['timestamp'].append(datetime.now())
        self.data_history['battery_voltage'].append(data.battery_voltage)
        self.data_history['battery_current'].append(data.battery_current)
        self.data_history['battery_soc'].append(data.battery_soc)
        self.data_history['battery_power'].append(data.battery_power)
        self.data_history['pv_voltage'].append(data.pv_voltage if data.pv_voltage else 0)
        self.data_history['pv_power'].append(data.pv_power if data.pv_power else 0)
        self.data_history['inverter_power'].append(data.inverter_power if data.inverter_power else 0)
        self.data_history['inverter_voltage'].append(data.inverter_voltage if data.inverter_voltage else 0)
        self.data_history['temp_dc'].append(data.temp_dc if data.temp_dc else 0)
        
        self.label_battery_voltage.config(text=f"{data.battery_voltage:.1f} V")
        
        current_text = f"{data.battery_current:+.1f} A"
        if data.battery_current > 0:
            self.label_battery_current.config(text=current_text, fg="green")
        else:
            self.label_battery_current.config(text=current_text, fg="red")
        
        self.label_soc.config(text=f"{data.battery_soc:.0f} %")
        self.label_battery_power.config(text=f"{data.battery_power:.0f} W")
        self.label_charge_state.config(text=data.charge_state)
        self.label_machine_state.config(text=data.machine_state if data.machine_state else "--")
        
        if data.temp_dc:
            self.label_temp_dc.config(text=f"{data.temp_dc:.1f} °C")
        
        if data.pv_voltage:
            self.label_pv_voltage.config(text=f"{data.pv_voltage:.1f} V")
        if data.pv_current:
            self.label_pv_current.config(text=f"{data.pv_current:.1f} A")
        if data.pv_power:
            self.label_pv_power.config(text=f"{data.pv_power:.0f} W")
        
        if data.grid_voltage:
            self.label_grid_voltage.config(text=f"{data.grid_voltage:.1f} V")
        if data.grid_frequency:
            self.label_grid_freq.config(text=f"{data.grid_frequency:.1f} Hz")
        if data.inverter_voltage:
            self.label_inverter_voltage.config(text=f"{data.inverter_voltage:.1f} V")
        if data.inverter_power:
            self.label_inverter_power.config(text=f"{data.inverter_power:.0f} W")
        if data.load_ratio:
            self.label_load_ratio.config(text=f"{data.load_ratio:.0f} %")
        
        if self.is_running:
            self.update_graph()
            
    def update_graph(self):
        """グラフ更新"""
        self.ax.clear()
        
        if not self.data_history['timestamp']:
            self.canvas.draw()
            return
            
        x_data = range(len(list(self.data_history['timestamp'])))
        graph_type = self.graph_var.get()
        
        if graph_type == "battery":
            self.ax.plot(x_data, list(self.data_history['battery_voltage']), 
                        label="バッテリー電圧", color="blue", linewidth=2)
            ax2 = self.ax.twinx()
            ax2.plot(x_data, list(self.data_history['battery_current']), 
                    label="バッテリー電流", color="green", linewidth=2, linestyle='--')
            ax2.set_ylabel("電流 (A)")
            ax2.legend(loc='upper right')
            self.ax.set_ylabel("電圧 (V)")
            self.ax.set_title("バッテリー情報")
            
        elif graph_type == "pv":
            self.ax.plot(x_data, list(self.data_history['pv_voltage']), 
                        label="PV電圧", color="blue", linewidth=2)
            ax2 = self.ax.twinx()
            ax2.plot(x_data, list(self.data_history['pv_power']), 
                    label="PV電力", color="orange", linewidth=2, linestyle='--')
            ax2.set_ylabel("電力 (W)")
            ax2.legend(loc='upper right')
            self.ax.set_ylabel("電圧 (V)")
            self.ax.set_title("PV 入力情報")
            
        elif graph_type == "output":
            self.ax.plot(x_data, list(self.data_history['inverter_voltage']), 
                        label="出力電圧", color="green", linewidth=2)
            ax2 = self.ax.twinx()
            ax2.plot(x_data, list(self.data_history['inverter_power']), 
                    label="出力電力", color="red", linewidth=2, linestyle='--')
            ax2.set_ylabel("電力 (W)")
            ax2.legend(loc='upper right')
            self.ax.set_ylabel("電圧 (V)")
            self.ax.set_title("インバーター出力情報")
            
        elif graph_type == "temperature":
            self.ax.plot(x_data, list(self.data_history['temp_dc']), 
                        label="DC温度", color="red", linewidth=2)
            self.ax.set_ylabel("温度 (°C)")
            self.ax.set_title("温度推移")
            self.ax.legend()
        
        self.ax.set_xlabel("サンプル数")
        self.ax.grid(True, alpha=0.3)
        self.canvas.draw()
        
    def save_settings(self):
        self.config['log_dir'] = self.entry_log_dir.get()
        messagebox.showinfo("成功", "設定を保存しました")
        
    def select_log_dir(self):
        dir_path = filedialog.askdirectory(title="ログ保存先を選択")
        if dir_path:
            self.entry_log_dir.delete(0, tk.END)
            self.entry_log_dir.insert(0, dir_path)


def main():
    root = tk.Tk()
    app = SRNEMonitorSimulator(root)
    root.mainloop()


if __name__ == "__main__":
    main()
