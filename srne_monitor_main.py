"""
SRNE 蓄電池監視 GUI アプリケーション V1.0
SRNEハイブリッドインバーター・蓄電池対応
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from datetime import datetime
from collections import deque
import threading
import csv
import os
from pathlib import Path

from srne_battery_controller import SRNEBatteryController, SRNEBatteryData
from bms_logger import CSVLogger

# 日本語フォント設定
plt.rcParams['font.sans-serif'] = ['MS Gothic', 'Yu Gothic', 'Hiragino Sans']
plt.rcParams['axes.unicode_minus'] = False


class SRNEMonitorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("SRNE 蓄電池監視システム V1.0")
        self.root.geometry("1400x800")
        self.root.resizable(True, True)
        
        # 初期化
        self.bms_controller = None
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
        
        # 設定
        self.config = {
            'port': 'COM3',
            'baudrate': 9600,
            'timeout': 1.0,
            'slave_id': 1,
            'log_dir': 'C:\\Users\\papa\\Documents\\python\\srne_logs'
        }
        
        self.setup_ui()
        
    def setup_ui(self):
        """UI の初期化"""
        # タブコントロール
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 各タブを作成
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
        
        # 各タブの内容を設定
        self.setup_monitor_tab()
        self.setup_pv_tab()
        self.setup_grid_tab()
        self.setup_graph_tab()
        self.setup_settings_tab()
        
    def setup_monitor_tab(self):
        """バッテリー監視タブ"""
        # 接続状態フレーム
        frame_connection = ttk.LabelFrame(self.tab_monitor, text="接続状態", padding=10)
        frame_connection.pack(fill=tk.X, padx=5, pady=5)
        
        self.label_status = tk.Label(
            frame_connection, 
            text="未接続", 
            font=("Arial", 14, "bold"),
            fg="red"
        )
        self.label_status.pack(side=tk.LEFT, padx=20)
        
        self.btn_connect = tk.Button(
            frame_connection,
            text="接続",
            command=self.connect_device,
            width=15,
            height=2
        )
        self.btn_connect.pack(side=tk.LEFT, padx=10)
        
        self.btn_disconnect = tk.Button(
            frame_connection,
            text="切断",
            command=self.disconnect_device,
            width=15,
            height=2,
            state=tk.DISABLED
        )
        self.btn_disconnect.pack(side=tk.LEFT, padx=10)
        
        # バッテリー情報フレーム
        frame_battery = ttk.LabelFrame(self.tab_monitor, text="バッテリー情報", padding=15)
        frame_battery.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # バッテリー電圧
        ttk.Label(frame_battery, text="バッテリー電圧:", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky=tk.W, pady=10
        )
        self.label_battery_voltage = tk.Label(
            frame_battery,
            text="-- V",
            font=("Arial", 24, "bold"),
            fg="blue"
        )
        self.label_battery_voltage.grid(row=0, column=1, sticky=tk.W, padx=20)
        
        # バッテリー電流
        ttk.Label(frame_battery, text="バッテリー電流:", font=("Arial", 12, "bold")).grid(
            row=1, column=0, sticky=tk.W, pady=10
        )
        self.label_battery_current = tk.Label(
            frame_battery,
            text="-- A",
            font=("Arial", 24, "bold"),
            fg="green"
        )
        self.label_battery_current.grid(row=1, column=1, sticky=tk.W, padx=20)
        
        # SOC
        ttk.Label(frame_battery, text="SOC:", font=("Arial", 12, "bold")).grid(
            row=0, column=2, sticky=tk.W, pady=10
        )
        self.label_soc = tk.Label(
            frame_battery,
            text="-- %",
            font=("Arial", 24, "bold"),
            fg="orange"
        )
        self.label_soc.grid(row=0, column=3, sticky=tk.W, padx=20)
        
        # 充電電力
        ttk.Label(frame_battery, text="充電電力:", font=("Arial", 12, "bold")).grid(
            row=1, column=2, sticky=tk.W, pady=10
        )
        self.label_battery_power = tk.Label(
            frame_battery,
            text="-- W",
            font=("Arial", 24, "bold"),
            fg="purple"
        )
        self.label_battery_power.grid(row=1, column=3, sticky=tk.W, padx=20)
        
        # 充電状態
        ttk.Label(frame_battery, text="充電状態:", font=("Arial", 12, "bold")).grid(
            row=2, column=0, sticky=tk.W, pady=10
        )
        self.label_charge_state = tk.Label(
            frame_battery,
            text="--",
            font=("Arial", 14),
            fg="black"
        )
        self.label_charge_state.grid(row=2, column=1, columnspan=3, sticky=tk.W, padx=20)
        
        # 機器状態
        ttk.Label(frame_battery, text="機器状態:", font=("Arial", 12, "bold")).grid(
            row=3, column=0, sticky=tk.W, pady=10
        )
        self.label_machine_state = tk.Label(
            frame_battery,
            text="--",
            font=("Arial", 14),
            fg="black"
        )
        self.label_machine_state.grid(row=3, column=1, columnspan=3, sticky=tk.W, padx=20)
        
        # 温度
        ttk.Label(frame_battery, text="DC温度:", font=("Arial", 12, "bold")).grid(
            row=4, column=0, sticky=tk.W, pady=10
        )
        self.label_temp_dc = tk.Label(
            frame_battery,
            text="-- °C",
            font=("Arial", 14),
            fg="red"
        )
        self.label_temp_dc.grid(row=4, column=1, sticky=tk.W, padx=20)
        
        ttk.Label(frame_battery, text="AC温度:", font=("Arial", 12, "bold")).grid(
            row=4, column=2, sticky=tk.W, pady=10
        )
        self.label_temp_ac = tk.Label(
            frame_battery,
            text="-- °C",
            font=("Arial", 14),
            fg="red"
        )
        self.label_temp_ac.grid(row=4, column=3, sticky=tk.W, padx=20)
        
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
        
        # グラフエリア
        frame_graph = ttk.Frame(self.tab_graph)
        frame_graph.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.fig = Figure(figsize=(12, 5), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=frame_graph)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
    def setup_settings_tab(self):
        """設定タブ"""
        frame_settings = ttk.LabelFrame(self.tab_settings, text="通信設定", padding=15)
        frame_settings.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(frame_settings, text="COM ポート:").grid(row=0, column=0, sticky=tk.W, pady=10)
        self.entry_port = ttk.Entry(frame_settings, width=20)
        self.entry_port.insert(0, self.config['port'])
        self.entry_port.grid(row=0, column=1, sticky=tk.W, padx=10)
        
        ttk.Label(frame_settings, text="ボーレート:").grid(row=1, column=0, sticky=tk.W, pady=10)
        self.entry_baudrate = ttk.Entry(frame_settings, width=20)
        self.entry_baudrate.insert(0, str(self.config['baudrate']))
        self.entry_baudrate.grid(row=1, column=1, sticky=tk.W, padx=10)
        
        ttk.Label(frame_settings, text="ログ保存先:").grid(row=2, column=0, sticky=tk.W, pady=10)
        self.entry_log_dir = ttk.Entry(frame_settings, width=40)
        self.entry_log_dir.insert(0, self.config['log_dir'])
        self.entry_log_dir.grid(row=2, column=1, sticky=tk.W, padx=10)
        
        ttk.Button(
            frame_settings, text="参照",
            command=self.select_log_dir
        ).grid(row=2, column=2, padx=5)
        
        frame_buttons = ttk.Frame(frame_settings)
        frame_buttons.grid(row=3, column=0, columnspan=3, pady=20)
        
        ttk.Button(
            frame_buttons, text="設定を保存",
            command=self.save_settings
        ).pack(side=tk.LEFT, padx=10)
        
    def connect_device(self):
        """デバイス接続"""
        try:
            self.bms_controller = SRNEBatteryController(
                port=self.config['port'],
                baudrate=self.config['baudrate'],
                timeout=self.config['timeout'],
                slave_id=self.config['slave_id']
            )
            
            if self.bms_controller.connect():
                self.is_running = True
                self.label_status.config(text="接続中", fg="green")
                self.btn_connect.config(state=tk.DISABLED)
                self.btn_disconnect.config(state=tk.NORMAL)
                
                # ログ機能初期化
                log_dir = Path(self.config['log_dir'])
                log_dir.mkdir(parents=True, exist_ok=True)
                
                log_file = log_dir / f"srne_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                self.csv_logger = CSVLogger(str(log_file))
                
                # 通信スレッド開始
                self.thread_communication = threading.Thread(
                    target=self.communication_loop,
                    daemon=True
                )
                self.thread_communication.start()
                
                messagebox.showinfo("成功", "SRNEに接続しました")
            else:
                messagebox.showerror("エラー", "デバイスに接続できません")
                
        except Exception as e:
            messagebox.showerror("エラー", f"接続エラー: {str(e)}")
            
    def disconnect_device(self):
        """デバイス切断"""
        try:
            self.is_running = False
            if self.bms_controller:
                self.bms_controller.disconnect()
            if self.csv_logger:
                self.csv_logger.close()
                
            self.label_status.config(text="未接続", fg="red")
            self.btn_connect.config(state=tk.NORMAL)
            self.btn_disconnect.config(state=tk.DISABLED)
            messagebox.showinfo("成功", "デバイスから切断しました")
            
        except Exception as e:
            messagebox.showerror("エラー", f"切断エラー: {str(e)}")
            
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
                print(f"通信エラー: {e}")
                
            time.sleep(0.5)
            
    def update_display(self, data: SRNEBatteryData):
        """画面更新"""
        # 履歴に追加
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
        
        # バッテリー情報更新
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
        if data.temp_ac:
            self.label_temp_ac.config(text=f"{data.temp_ac:.1f} °C")
        
        # PV情報更新
        if data.pv_voltage:
            self.label_pv_voltage.config(text=f"{data.pv_voltage:.1f} V")
        if data.pv_current:
            self.label_pv_current.config(text=f"{data.pv_current:.1f} A")
        if data.pv_power:
            self.label_pv_power.config(text=f"{data.pv_power:.0f} W")
        
        # グリッド・インバーター情報更新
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
        
        # グラフ更新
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
        """設定保存"""
        try:
            self.config['port'] = self.entry_port.get()
            self.config['baudrate'] = int(self.entry_baudrate.get())
            self.config['log_dir'] = self.entry_log_dir.get()
            messagebox.showinfo("成功", "設定を保存しました")
        except ValueError:
            messagebox.showerror("エラー", "入力値が不正です")
            
    def select_log_dir(self):
        """ログディレクトリ選択"""
        dir_path = filedialog.askdirectory(title="ログ保存先を選択")
        if dir_path:
            self.entry_log_dir.delete(0, tk.END)
            self.entry_log_dir.insert(0, dir_path)


def main():
    root = tk.Tk()
    app = SRNEMonitorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
