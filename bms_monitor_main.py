"""
BMS モニタリング GUI アプリケーション
USB経由 ModBus RTU 通信でバッテリー情報を取得・表示
"""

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

# カスタムモジュール
from bms_modbus_controller import BMSController, BMSData
from bms_logger import CSVLogger

# 日本語フォント設定
plt.rcParams['font.sans-serif'] = ['MS Gothic', 'Yu Gothic', 'Hiragino Sans']
plt.rcParams['axes.unicode_minus'] = False


class BMSMonitorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("BMS モニタリングシステム V1.0")
        self.root.geometry("1200x700")
        self.root.resizable(True, True)
        
        # 初期化
        self.bms_controller = None
        self.csv_logger = None
        self.is_running = False
        self.data_history = {
            'timestamp': deque(maxlen=300),
            'pack_voltage': deque(maxlen=300),
            'current': deque(maxlen=300),
            'cell_voltages': deque(maxlen=300),
            'temperatures': deque(maxlen=300)
        }
        
        # 設定
        self.config = {
            'port': 'COM3',
            'baudrate': 9600,
            'timeout': 1.0,
            'slave_id': 1,
            'log_interval': 1,  # 秒
            'log_dir': 'C:\\Users\\papa\\Documents\\python\\bms_logs'
        }
        
        self.setup_ui()
        
    def setup_ui(self):
        """UI の初期化"""
        # タブコントロール
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 各タブを作成
        self.tab_monitor = ttk.Frame(self.notebook)
        self.tab_graph = ttk.Frame(self.notebook)
        self.tab_settings = ttk.Frame(self.notebook)
        self.tab_logs = ttk.Frame(self.notebook)
        
        self.notebook.add(self.tab_monitor, text="リアルタイム監視")
        self.notebook.add(self.tab_graph, text="グラフ表示")
        self.notebook.add(self.tab_settings, text="設定")
        self.notebook.add(self.tab_logs, text="ログ")
        
        # 各タブの内容を設定
        self.setup_monitor_tab()
        self.setup_graph_tab()
        self.setup_settings_tab()
        self.setup_logs_tab()
        
    def setup_monitor_tab(self):
        """リアルタイム監視タブ"""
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
        
        # データ表示フレーム
        frame_data = ttk.LabelFrame(self.tab_monitor, text="バッテリー情報", padding=15)
        frame_data.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # パック電圧
        ttk.Label(frame_data, text="パック電圧:", font=("Arial", 12, "bold")).grid(
            row=0, column=0, sticky=tk.W, pady=10
        )
        self.label_pack_voltage = tk.Label(
            frame_data,
            text="-- V",
            font=("Arial", 24, "bold"),
            fg="blue"
        )
        self.label_pack_voltage.grid(row=0, column=1, sticky=tk.W, padx=20)
        
        # 電流
        ttk.Label(frame_data, text="電流:", font=("Arial", 12, "bold")).grid(
            row=1, column=0, sticky=tk.W, pady=10
        )
        self.label_current = tk.Label(
            frame_data,
            text="-- A",
            font=("Arial", 24, "bold"),
            fg="green"
        )
        self.label_current.grid(row=1, column=1, sticky=tk.W, padx=20)
        
        # セル電圧情報フレーム
        frame_cells = ttk.LabelFrame(frame_data, text="セル電圧", padding=10)
        frame_cells.grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=10)
        
        self.label_cell_voltages = tk.Label(
            frame_cells,
            text="接続待機中...",
            font=("Arial", 10),
            justify=tk.LEFT
        )
        self.label_cell_voltages.pack(fill=tk.BOTH, expand=True)
        
        # 温度情報フレーム
        frame_temps = ttk.LabelFrame(frame_data, text="温度", padding=10)
        frame_temps.grid(row=3, column=0, columnspan=2, sticky=tk.EW, pady=10)
        
        self.label_temperatures = tk.Label(
            frame_temps,
            text="接続待機中...",
            font=("Arial", 10),
            justify=tk.LEFT
        )
        self.label_temperatures.pack(fill=tk.BOTH, expand=True)
        
    def setup_graph_tab(self):
        """グラフ表示タブ"""
        frame_graph = ttk.Frame(self.tab_graph)
        frame_graph.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # グラフ選択
        frame_graph_select = ttk.Frame(self.tab_graph)
        frame_graph_select.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(frame_graph_select, text="グラフ選択:").pack(side=tk.LEFT, padx=5)
        
        self.graph_var = tk.StringVar(value="voltage")
        ttk.Radiobutton(
            frame_graph_select,
            text="電圧",
            variable=self.graph_var,
            value="voltage",
            command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Radiobutton(
            frame_graph_select,
            text="電流",
            variable=self.graph_var,
            value="current",
            command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Radiobutton(
            frame_graph_select,
            text="温度",
            variable=self.graph_var,
            value="temperature",
            command=self.update_graph
        ).pack(side=tk.LEFT, padx=5)
        
        # グラフエリア
        self.fig = Figure(figsize=(10, 5), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.fig, master=frame_graph)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
    def setup_settings_tab(self):
        """設定タブ"""
        frame_settings = ttk.LabelFrame(self.tab_settings, text="通信設定", padding=15)
        frame_settings.pack(fill=tk.X, padx=5, pady=5)
        
        # COM ポート
        ttk.Label(frame_settings, text="COM ポート:").grid(row=0, column=0, sticky=tk.W, pady=10)
        self.entry_port = ttk.Entry(frame_settings, width=20)
        self.entry_port.insert(0, self.config['port'])
        self.entry_port.grid(row=0, column=1, sticky=tk.W, padx=10)
        
        # ボーレート
        ttk.Label(frame_settings, text="ボーレート:").grid(row=1, column=0, sticky=tk.W, pady=10)
        self.entry_baudrate = ttk.Entry(frame_settings, width=20)
        self.entry_baudrate.insert(0, str(self.config['baudrate']))
        self.entry_baudrate.grid(row=1, column=1, sticky=tk.W, padx=10)
        
        # スレーブID
        ttk.Label(frame_settings, text="スレーブID:").grid(row=2, column=0, sticky=tk.W, pady=10)
        self.entry_slave_id = ttk.Entry(frame_settings, width=20)
        self.entry_slave_id.insert(0, str(self.config['slave_id']))
        self.entry_slave_id.grid(row=2, column=1, sticky=tk.W, padx=10)
        
        # ログディレクトリ
        ttk.Label(frame_settings, text="ログ保存先:").grid(row=3, column=0, sticky=tk.W, pady=10)
        self.entry_log_dir = ttk.Entry(frame_settings, width=40)
        self.entry_log_dir.insert(0, self.config['log_dir'])
        self.entry_log_dir.grid(row=3, column=1, sticky=tk.W, padx=10)
        
        ttk.Button(
            frame_settings,
            text="参照",
            command=self.select_log_dir
        ).grid(row=3, column=2, padx=5)
        
        # ボタンフレーム
        frame_buttons = ttk.Frame(frame_settings)
        frame_buttons.grid(row=4, column=0, columnspan=3, pady=20)
        
        ttk.Button(
            frame_buttons,
            text="設定を保存",
            command=self.save_settings
        ).pack(side=tk.LEFT, padx=10)
        
        ttk.Button(
            frame_buttons,
            text="デフォルト",
            command=self.reset_settings
        ).pack(side=tk.LEFT, padx=10)
        
    def setup_logs_tab(self):
        """ログタブ"""
        frame_logs = ttk.LabelFrame(self.tab_logs, text="ログファイル", padding=15)
        frame_logs.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # ログリスト
        frame_list = ttk.Frame(frame_logs)
        frame_list.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(frame_list)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.listbox_logs = tk.Listbox(
            frame_list,
            yscrollcommand=scrollbar.set,
            font=("Courier", 10)
        )
        self.listbox_logs.pack(fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.listbox_logs.yview)
        
        # ボタンフレーム
        frame_buttons = ttk.Frame(frame_logs)
        frame_buttons.pack(fill=tk.X, pady=10)
        
        ttk.Button(
            frame_buttons,
            text="ログディレクトリを開く",
            command=self.open_log_dir
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            frame_buttons,
            text="リスト更新",
            command=self.refresh_log_list
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            frame_buttons,
            text="選択ファイルを削除",
            command=self.delete_selected_log
        ).pack(side=tk.LEFT, padx=5)
        
        # 初期表示
        self.refresh_log_list()
        
    def connect_device(self):
        """デバイス接続"""
        try:
            self.bms_controller = BMSController(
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
                
                log_file = log_dir / f"bms_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                self.csv_logger = CSVLogger(str(log_file))
                
                # 通信スレッド開始
                self.thread_communication = threading.Thread(
                    target=self.communication_loop,
                    daemon=True
                )
                self.thread_communication.start()
                
                messagebox.showinfo("成功", "デバイスに接続しました")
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
                
            time.sleep(0.1)
            
    def update_display(self, data: BMSData):
        """画面更新"""
        # 履歴に追加
        self.data_history['timestamp'].append(datetime.now())
        self.data_history['pack_voltage'].append(data.pack_voltage)
        self.data_history['current'].append(data.current)
        self.data_history['cell_voltages'].append(data.cell_voltages)
        self.data_history['temperatures'].append(data.temperatures)
        
        # パック電圧
        self.label_pack_voltage.config(text=f"{data.pack_voltage:.2f} V")
        
        # 電流
        current_text = f"{data.current:.2f} A"
        self.label_current.config(text=current_text)
        
        # セル電圧
        cell_text = "  ".join([f"S{i+1}: {v:.3f}V" for i, v in enumerate(data.cell_voltages)])
        self.label_cell_voltages.config(text=cell_text)
        
        # 温度
        temp_text = "  ".join([f"T{i+1}: {t:.1f}°C" for i, t in enumerate(data.temperatures)])
        self.label_temperatures.config(text=temp_text)
        
        # グラフ更新
        if self.is_running:
            self.update_graph()
            
    def update_graph(self):
        """グラフ更新"""
        self.ax.clear()
        
        if not self.data_history['timestamp']:
            self.canvas.draw()
            return
            
        timestamps = list(self.data_history['timestamp'])
        graph_type = self.graph_var.get()
        
        if graph_type == "voltage":
            # パック電圧とセル電圧を表示
            pack_voltages = list(self.data_history['pack_voltage'])
            self.ax.plot(range(len(pack_voltages)), pack_voltages, 
                        label="パック電圧", color="blue", linewidth=2, marker='o', markersize=3)
            
            # セル電圧の最新データを平均値として表示
            cell_vols = list(self.data_history['cell_voltages'])
            if cell_vols and isinstance(cell_vols[-1], list) and len(cell_vols[-1]) > 0:
                cell_avg = [sum(cv) / len(cv) if isinstance(cv, list) else 0 for cv in cell_vols]
                self.ax.plot(range(len(cell_avg)), cell_avg, 
                            label="セル平均電圧", color="cyan", linewidth=1, linestyle='--')
            
            self.ax.set_ylabel("電圧 (V)")
            self.ax.set_title("電圧推移")
            self.ax.legend()
            
        elif graph_type == "current":
            currents = list(self.data_history['current'])
            self.ax.plot(range(len(currents)), currents, 
                        label="電流", color="green", linewidth=2, marker='s', markersize=3)
            
            # 充放電判定色分け
            colors = ['green' if c >= 0 else 'red' for c in currents]
            self.ax.scatter(range(len(currents)), currents, c=colors, alpha=0.5, s=30)
            
            self.ax.set_ylabel("電流 (A)")
            self.ax.set_title("電流推移（緑:充電、赤:放電）")
            self.ax.axhline(y=0, color='k', linestyle='-', linewidth=0.5)
            self.ax.legend()
            
        elif graph_type == "temperature":
            temps = list(self.data_history['temperatures'])
            if temps and isinstance(temps[-1], list):
                # センサごとの温度推移
                max_sensors = max(len(t) if isinstance(t, list) else 0 for t in temps)
                
                for sensor_idx in range(max_sensors):
                    sensor_temps = []
                    for temp_data in temps:
                        if isinstance(temp_data, list) and len(temp_data) > sensor_idx:
                            sensor_temps.append(temp_data[sensor_idx])
                    
                    if sensor_temps:
                        self.ax.plot(range(len(sensor_temps)), sensor_temps, 
                                   label=f"温度センサ {sensor_idx+1}", 
                                   marker='o', markersize=3, alpha=0.7)
            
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
            self.config['slave_id'] = int(self.entry_slave_id.get())
            self.config['log_dir'] = self.entry_log_dir.get()
            
            messagebox.showinfo("成功", "設定を保存しました")
            
        except ValueError:
            messagebox.showerror("エラー", "入力値が不正です")
            
    def reset_settings(self):
        """デフォルト設定に戻す"""
        self.config = {
            'port': 'COM3',
            'baudrate': 9600,
            'timeout': 1.0,
            'slave_id': 1,
            'log_interval': 1,
            'log_dir': 'C:\\Users\\papa\\Documents\\python\\bms_logs'
        }
        self.entry_port.delete(0, tk.END)
        self.entry_port.insert(0, self.config['port'])
        self.entry_baudrate.delete(0, tk.END)
        self.entry_baudrate.insert(0, str(self.config['baudrate']))
        self.entry_slave_id.delete(0, tk.END)
        self.entry_slave_id.insert(0, str(self.config['slave_id']))
        self.entry_log_dir.delete(0, tk.END)
        self.entry_log_dir.insert(0, self.config['log_dir'])
        messagebox.showinfo("成功", "デフォルト設定に戻しました")
        
    def select_log_dir(self):
        """ログディレクトリ選択"""
        dir_path = filedialog.askdirectory(title="ログ保存先を選択")
        if dir_path:
            self.entry_log_dir.delete(0, tk.END)
            self.entry_log_dir.insert(0, dir_path)
            
    def refresh_log_list(self):
        """ログリスト更新"""
        self.listbox_logs.delete(0, tk.END)
        log_dir = Path(self.config['log_dir'])
        
        if log_dir.exists():
            for log_file in sorted(log_dir.glob('*.csv'), reverse=True):
                self.listbox_logs.insert(tk.END, log_file.name)
                
    def open_log_dir(self):
        """ログディレクトリを開く"""
        log_dir = Path(self.config['log_dir'])
        if log_dir.exists():
            os.startfile(str(log_dir))
        else:
            messagebox.showwarning("警告", "ログディレクトリが存在しません")
            
    def delete_selected_log(self):
        """選択ファイルを削除"""
        selection = self.listbox_logs.curselection()
        if selection:
            filename = self.listbox_logs.get(selection[0])
            log_file = Path(self.config['log_dir']) / filename
            
            if messagebox.askyesno("確認", f"ファイル '{filename}' を削除してもよろしいですか？"):
                try:
                    log_file.unlink()
                    self.refresh_log_list()
                    messagebox.showinfo("成功", "ファイルを削除しました")
                except Exception as e:
                    messagebox.showerror("エラー", f"削除エラー: {e}")
        else:
            messagebox.showwarning("警告", "削除するファイルを選択してください")


def main():
    root = tk.Tk()
    app = BMSMonitorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
