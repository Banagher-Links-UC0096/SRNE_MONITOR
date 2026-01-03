"""
BMS モニタリング GUI - シミュレーターモード
実際のハードウェアがない場合のテスト用
"""

from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import pandas as pd
from datetime import datetime
from collections import deque
import threading
import csv
import os
from pathlib import Path
import math
import random
import numpy as np

# 日本語フォント設定
plt.rcParams['font.sans-serif'] = ['MS Gothic', 'Yu Gothic', 'Hiragino Sans']
plt.rcParams['axes.unicode_minus'] = False


@dataclass
class SimulatedBMSData:
    """シミュレーション用バッテリーデータ"""
    timestamp: str
    pack_voltage: float
    current: float
    cell_voltages: list
    temperatures: list
    soc: float
    soh: float


class SimulatedBMSController:
    """シミュレーション用BMS コントローラー"""
    
    def __init__(self):
        self.is_connected = False
        self.time_counter = 0
        
    def connect(self):
        self.is_connected = True
        return True
        
    def disconnect(self):
        self.is_connected = False
        
    def read_battery_data(self):
        """シミュレーション用のバッテリーデータを生成"""
        if not self.is_connected:
            return None
            
        self.time_counter += 1
        
        # 時間経過に応じた数値変化をシミュレート
        base_voltage = 48.0
        voltage_noise = 0.3 * math.sin(self.time_counter * 0.05)
        pack_voltage = base_voltage + voltage_noise
        
        # 電流（充放電サイクル）
        current = 50 * math.sin(self.time_counter * 0.02) + np.random.normal(0, 2)
        
        # SOC（充電状態）
        soc = 50 + 30 * math.sin(self.time_counter * 0.01)
        soc = max(0, min(100, soc))
        
        # SOH（健全性）
        soh = 95 - 0.01 * self.time_counter
        soh = max(50, soh)
        
        # セル電圧（16セル）
        cell_voltages = []
        for i in range(16):
            base_cell = (pack_voltage / 16) + 0.1 * math.sin(self.time_counter * 0.03 + i)
            cell_voltage = base_cell + np.random.normal(0, 0.01)
            cell_voltages.append(max(2.5, min(4.2, cell_voltage)))
        
        # 温度（複数センサ）
        temperatures = []
        for i in range(4):
            base_temp = 25 + 10 * math.sin(self.time_counter * 0.01 + i)
            temp = base_temp + np.random.normal(0, 0.5)
            temperatures.append(max(0, min(60, temp)))
        
        return SimulatedBMSData(
            timestamp=datetime.now().isoformat(),
            pack_voltage=pack_voltage,
            current=current,
            cell_voltages=cell_voltages,
            temperatures=temperatures,
            soc=soc,
            soh=soh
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
            self.csv_writer = csv.writer(self.file_handle)
            
            if self.log_file_path.stat().st_size == 0:
                headers = [
                    'Timestamp',
                    'Pack Voltage (V)',
                    'Current (A)',
                    'SOC (%)',
                    'SOH (%)',
                    'Cell Voltages (V)',
                    'Temperatures (°C)'
                ]
                self.csv_writer.writerow(headers)
                self.file_handle.flush()
                
        except Exception as e:
            print(f"ログファイルオープンエラー: {e}")
            
    def log_data(self, data):
        if not self.csv_writer:
            return
            
        try:
            cell_voltages_str = ', '.join([f"{v:.3f}" for v in data.cell_voltages])
            temperatures_str = ', '.join([f"{t:.1f}" for t in data.temperatures])
            
            row = [
                data.timestamp,
                f"{data.pack_voltage:.2f}",
                f"{data.current:.2f}",
                f"{data.soc:.1f}",
                f"{data.soh:.1f}",
                cell_voltages_str,
                temperatures_str
            ]
            
            self.csv_writer.writerow(row)
            self.file_handle.flush()
            
        except Exception as e:
            print(f"データ記録エラー: {e}")
            
    def close(self):
        if self.file_handle:
            self.file_handle.close()


class BMSMonitorSimulator:
    """BMS モニタリング GUI (シミュレーターモード)"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("BMS モニタリングシステム V1.0 (シミュレーターモード)")
        self.root.geometry("1200x700")
        
        self.bms_controller = SimulatedBMSController()
        self.csv_logger = None
        self.is_running = False
        self.data_history = {
            'timestamp': deque(maxlen=300),
            'pack_voltage': deque(maxlen=300),
            'current': deque(maxlen=300),
            'cell_voltages': deque(maxlen=300),
            'temperatures': deque(maxlen=300),
            'soc': deque(maxlen=300),
            'soh': deque(maxlen=300)
        }
        
        self.config = {
            'log_dir': 'C:\\Users\\papa\\Documents\\python\\bms_logs'
        }
        
        self.setup_ui()
        
    def setup_ui(self):
        """UI 初期化"""
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.tab_monitor = ttk.Frame(self.notebook)
        self.tab_graph = ttk.Frame(self.notebook)
        self.tab_settings = ttk.Frame(self.notebook)
        self.tab_logs = ttk.Frame(self.notebook)
        
        self.notebook.add(self.tab_monitor, text="リアルタイム監視")
        self.notebook.add(self.tab_graph, text="グラフ表示")
        self.notebook.add(self.tab_settings, text="設定")
        self.notebook.add(self.tab_logs, text="ログ")
        
        self.setup_monitor_tab()
        self.setup_graph_tab()
        self.setup_settings_tab()
        self.setup_logs_tab()
        
    def setup_monitor_tab(self):
        """モニタリングタブ"""
        frame_connection = ttk.LabelFrame(self.tab_monitor, text="接続状態", padding=10)
        frame_connection.pack(fill=tk.X, padx=5, pady=5)
        
        self.label_status = tk.Label(
            frame_connection, text="未接続", font=("Arial", 14, "bold"), fg="red"
        )
        self.label_status.pack(side=tk.LEFT, padx=20)
        
        self.btn_connect = tk.Button(
            frame_connection, text="接続", command=self.connect_device,
            width=15, height=2
        )
        self.btn_connect.pack(side=tk.LEFT, padx=10)
        
        self.btn_disconnect = tk.Button(
            frame_connection, text="切断", command=self.disconnect_device,
            width=15, height=2, state=tk.DISABLED
        )
        self.btn_disconnect.pack(side=tk.LEFT, padx=10)
        
        frame_data = ttk.LabelFrame(self.tab_monitor, text="バッテリー情報", padding=15)
        frame_data.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        ttk.Label(frame_data, text="パック電圧:", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky=tk.W, pady=10
        )
        self.label_pack_voltage = tk.Label(
            frame_data, text="-- V", font=("Arial", 24, "bold"), fg="blue"
        )
        self.label_pack_voltage.grid(row=0, column=1, sticky=tk.W, padx=20)
        
        ttk.Label(frame_data, text="電流:", font=("Arial", 12, "bold")).grid(
            row=1, column=0, sticky=tk.W, pady=10
        )
        self.label_current = tk.Label(
            frame_data, text="-- A", font=("Arial", 24, "bold"), fg="green"
        )
        self.label_current.grid(row=1, column=1, sticky=tk.W, padx=20)
        
        ttk.Label(frame_data, text="SOC:", font=("Arial", 12, "bold")).grid(
            row=0, column=2, sticky=tk.W, pady=10
        )
        self.label_soc = tk.Label(
            frame_data, text="-- %", font=("Arial", 24, "bold"), fg="orange"
        )
        self.label_soc.grid(row=0, column=3, sticky=tk.W, padx=20)
        
        ttk.Label(frame_data, text="SOH:", font=("Arial", 12, "bold")).grid(
            row=1, column=2, sticky=tk.W, pady=10
        )
        self.label_soh = tk.Label(
            frame_data, text="-- %", font=("Arial", 24, "bold"), fg="purple"
        )
        self.label_soh.grid(row=1, column=3, sticky=tk.W, padx=20)
        
        frame_cells = ttk.LabelFrame(frame_data, text="セル電圧", padding=10)
        frame_cells.grid(row=2, column=0, columnspan=4, sticky=tk.EW, pady=10)
        
        self.label_cell_voltages = tk.Label(
            frame_cells, text="接続待機中...", font=("Arial", 9), justify=tk.LEFT
        )
        self.label_cell_voltages.pack(fill=tk.BOTH, expand=True)
        
        frame_temps = ttk.LabelFrame(frame_data, text="温度", padding=10)
        frame_temps.grid(row=3, column=0, columnspan=4, sticky=tk.EW, pady=10)
        
        self.label_temperatures = tk.Label(
            frame_temps, text="接続待機中...", font=("Arial", 9), justify=tk.LEFT
        )
        self.label_temperatures.pack(fill=tk.BOTH, expand=True)
        
    def setup_graph_tab(self):
        """グラフタブ"""
        frame_graph_select = ttk.Frame(self.tab_graph)
        frame_graph_select.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(frame_graph_select, text="グラフ選択:").pack(side=tk.LEFT, padx=5)
        
        self.graph_var = tk.StringVar(value="voltage")
        ttk.Radiobutton(
            frame_graph_select, text="電圧", variable=self.graph_var,
            value="voltage", command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Radiobutton(
            frame_graph_select, text="電流", variable=self.graph_var,
            value="current", command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Radiobutton(
            frame_graph_select, text="温度", variable=self.graph_var,
            value="temperature", command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Radiobutton(
            frame_graph_select, text="SOC/SOH", variable=self.graph_var,
            value="soc_soh", command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        frame_graph = ttk.Frame(self.tab_graph)
        frame_graph.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.fig = Figure(figsize=(10, 5), dpi=100)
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
        
    def setup_logs_tab(self):
        """ログタブ"""
        frame_logs = ttk.LabelFrame(self.tab_logs, text="ログファイル", padding=15)
        frame_logs.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        frame_list = ttk.Frame(frame_logs)
        frame_list.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(frame_list)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.listbox_logs = tk.Listbox(
            frame_list, yscrollcommand=scrollbar.set, font=("Courier", 10)
        )
        self.listbox_logs.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.listbox_logs.yview)
        
        frame_buttons = ttk.Frame(frame_logs)
        frame_buttons.pack(fill=tk.X, pady=10)
        
        ttk.Button(
            frame_buttons, text="ログディレクトリを開く",
            command=self.open_log_dir
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            frame_buttons, text="リスト更新",
            command=self.refresh_log_list
        ).pack(side=tk.LEFT, padx=5)
        
        self.refresh_log_list()
        
    def connect_device(self):
        """接続"""
        try:
            if self.bms_controller.connect():
                self.is_running = True
                self.label_status.config(text="接続中 (シミュレーター)", fg="green")
                self.btn_connect.config(state=tk.DISABLED)
                self.btn_disconnect.config(state=tk.NORMAL)
                
                log_dir = Path(self.config['log_dir'])
                log_dir.mkdir(parents=True, exist_ok=True)
                log_file = log_dir / f"bms_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                self.csv_logger = CSVLogger(str(log_file))
                
                self.thread = threading.Thread(
                    target=self.communication_loop, daemon=True
                )
                self.thread.start()
                
                messagebox.showinfo("成功", "シミュレーターに接続しました")
        except Exception as e:
            messagebox.showerror("エラー", f"接続エラー: {str(e)}")
            
    def disconnect_device(self):
        """切断"""
        self.is_running = False
        self.bms_controller.disconnect()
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
                data = self.bms_controller.read_battery_data()
                if data:
                    self.update_display(data)
                    if self.csv_logger:
                        self.csv_logger.log_data(data)
            except Exception as e:
                print(f"エラー: {e}")
                
            time.sleep(0.5)
            
    def update_display(self, data):
        """画面更新"""
        self.data_history['timestamp'].append(datetime.now())
        self.data_history['pack_voltage'].append(data.pack_voltage)
        self.data_history['current'].append(data.current)
        self.data_history['cell_voltages'].append(data.cell_voltages)
        self.data_history['temperatures'].append(data.temperatures)
        self.data_history['soc'].append(data.soc)
        self.data_history['soh'].append(data.soh)
        
        self.label_pack_voltage.config(text=f"{data.pack_voltage:.2f} V")
        self.label_current.config(text=f"{data.current:.2f} A")
        self.label_soc.config(text=f"{data.soc:.1f} %")
        self.label_soh.config(text=f"{data.soh:.1f} %")
        
        cell_text = "  ".join([f"S{i+1}:{v:.2f}V" for i, v in enumerate(data.cell_voltages)])
        self.label_cell_voltages.config(text=cell_text)
        
        temp_text = "  ".join([f"T{i+1}:{t:.1f}°C" for i, t in enumerate(data.temperatures)])
        self.label_temperatures.config(text=temp_text)
        
        if self.is_running:
            self.update_graph()
            
    def update_graph(self):
        """グラフ更新"""
        self.ax.clear()
        
        if not self.data_history['timestamp']:
            self.canvas.draw()
            return
            
        graph_type = self.graph_var.get()
        
        if graph_type == "voltage":
            self.ax.plot(list(self.data_history['pack_voltage']),
                        label="パック電圧", color="blue", linewidth=2)
            self.ax.set_ylabel("電圧 (V)")
            
        elif graph_type == "current":
            self.ax.plot(list(self.data_history['current']),
                        label="電流", color="green", linewidth=2)
            self.ax.axhline(y=0, color='k', linestyle='-', linewidth=0.5)
            self.ax.set_ylabel("電流 (A)")
            
        elif graph_type == "temperature":
            temps = list(self.data_history['temperatures'])
            if temps:
                for sensor_idx in range(4):
                    sensor_temps = [t[sensor_idx] for t in temps if len(t) > sensor_idx]
                    if sensor_temps:
                        self.ax.plot(sensor_temps, label=f"温度{sensor_idx+1}", alpha=0.7)
                        
            self.ax.set_ylabel("温度 (°C)")
            
        elif graph_type == "soc_soh":
            self.ax.plot(list(self.data_history['soc']), label="SOC", color="orange")
            self.ax.plot(list(self.data_history['soh']), label="SOH", color="purple")
            self.ax.set_ylabel("(%)")
            self.ax.set_ylim(0, 105)
            
        self.ax.set_xlabel("サンプル数")
        self.ax.grid(True, alpha=0.3)
        self.ax.legend()
        self.canvas.draw()
        
    def save_settings(self):
        self.config['log_dir'] = self.entry_log_dir.get()
        messagebox.showinfo("成功", "設定を保存しました")
        
    def select_log_dir(self):
        dir_path = filedialog.askdirectory(title="ログ保存先を選択")
        if dir_path:
            self.entry_log_dir.delete(0, tk.END)
            self.entry_log_dir.insert(0, dir_path)
            
    def refresh_log_list(self):
        self.listbox_logs.delete(0, tk.END)
        log_dir = Path(self.config['log_dir'])
        
        if log_dir.exists():
            for log_file in sorted(log_dir.glob('*.csv'), reverse=True):
                self.listbox_logs.insert(tk.END, log_file.name)
                
    def open_log_dir(self):
        log_dir = Path(self.config['log_dir'])
        if log_dir.exists():
            os.startfile(str(log_dir))
        else:
            messagebox.showwarning("警告", "ログディレクトリが存在しません")


def main():
    root = tk.Tk()
    app = BMSMonitorSimulator(root)
    root.mainloop()


if __name__ == "__main__":
    main()
