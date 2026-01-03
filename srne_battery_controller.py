"""
SRNE 蓄電池監視専用版
SRNEハイブリッドインバーター・蓄電池対応 ModBus RTU コントローラー
"""

import serial
import struct
from dataclasses import dataclass
from typing import List, Optional, Dict
import time


@dataclass
class SRNEBatteryData:
    """SRNE蓄電池データクラス"""
    timestamp: str  # ISO format datetime
    battery_voltage: float  # バッテリー電圧 (V)
    battery_current: float  # バッテリー電流 (A) 正:充電、負:放電
    battery_soc: float  # バッテリーSOC (%)
    battery_power: float  # 充電電力 (W)
    charge_state: str  # 充電状態 (未充電/CC充電/CV充電/浮遊充電など)
    
    # PV パネル情報
    pv_voltage: Optional[float] = None  # PV電圧 (V)
    pv_current: Optional[float] = None  # PV電流 (A)
    pv_power: Optional[float] = None    # PV電力 (W)
    
    # グリッド情報
    grid_voltage: Optional[float] = None  # グリッド電圧 (V)
    grid_current: Optional[float] = None  # グリッド電流 (A)
    grid_frequency: Optional[float] = None  # グリッド周波数 (Hz)
    
    # インバーター出力
    inverter_voltage: Optional[float] = None  # 出力電圧 (V)
    inverter_current: Optional[float] = None  # 出力電流 (A)
    inverter_frequency: Optional[float] = None  # 出力周波数 (Hz)
    inverter_power: Optional[float] = None  # 出力電力 (W)
    
    # 温度
    temp_dc: Optional[float] = None  # DC温度 (°C)
    temp_ac: Optional[float] = None  # AC温度 (°C)
    temp_tr: Optional[float] = None  # トランス温度 (°C)
    
    # 機器状態
    machine_state: Optional[str] = None  # 機器状態
    load_ratio: Optional[float] = None  # 負荷率 (%)


class SRNEBatteryController:
    """SRNE蓄電池 ModBus RTU コントローラー"""
    
    # SRNE ModBus RTU レジスタアドレス
    # バッテリー関連
    REG_BATTERY_VOLTAGE = 0x0101      # バッテリー電圧
    REG_BATTERY_CURRENT = 0x0102      # バッテリー電流
    REG_BATTERY_SOC = 0x0100          # バッテリーSOC
    REG_CHARGE_POWER = 0x010E         # 充電電力
    REG_CHARGE_STATE = 0x010B         # 充電状態
    
    # PV パネル関連
    REG_PV_VOLTAGE = 0x0107
    REG_PV_CURRENT = 0x0108
    REG_PV_POWER = 0x0109
    REG_PV_CHARGE_CURRENT = 0x0224
    
    # グリッド関連
    REG_GRID_VOLTAGE = 0x0213
    REG_GRID_CURRENT = 0x0214
    REG_GRID_FREQUENCY = 0x0215
    REG_GRID_CHARGE_CURRENT = 0x021E
    
    # インバーター出力
    REG_INVERTER_VOLTAGE = 0x0216
    REG_INVERTER_CURRENT = 0x0219
    REG_INVERTER_FREQUENCY = 0x0218
    REG_INVERTER_POWER = 0x021B
    
    # 温度
    REG_TEMP_DC = 0x0221
    REG_TEMP_AC = 0x0222
    REG_TEMP_TR = 0x0223
    
    # 機器状態
    REG_MACHINE_STATE = 0x0210
    REG_LOAD_RATIO = 0x021F
    
    # 充電状態マッピング
    CHARGE_STATE_MAP = {
        0: "未充電",
        1: "定電流(CC)充電",
        2: "定電圧(CV)充電",
        4: "浮遊充電",
        6: "充電中1",
        7: "充電中2"
    }
    
    # 機器状態マッピング
    MACHINE_STATE_MAP = {
        0: "未定義",
        1: "起動",
        2: "待機",
        3: "初期化",
        4: "省電力",
        5: "商用出力",
        6: "インバーター出力",
        7: "系統出力",
        8: "混合出力",
        11: "停止",
        12: "故障"
    }
    
    def __init__(self, port='COM3', baudrate=9600, timeout=1.0, slave_id=1):
        """
        Parameters:
            port: COM ポート (例: 'COM3')
            baudrate: ボーレート (9600)
            timeout: タイムアウト (秒)
            slave_id: ModBus スレーブID (SRNE: 1)
        """
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.slave_id = slave_id
        self.serial_port = None
        
    def connect(self) -> bool:
        """デバイスに接続"""
        try:
            self.serial_port = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE
            )
            print(f"SRNE接続成功: {self.port} ({self.baudrate}bps)")
            time.sleep(1)
            return True
            
        except serial.SerialException as e:
            print(f"接続失敗: {e}")
            return False
            
    def disconnect(self):
        """デバイスから切断"""
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
            print("SRNEから切断しました")
            
    def _calculate_crc16(self, data: bytes) -> bytes:
        """CRC-16 計算"""
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 1:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        
        return bytes([crc & 0xFF, (crc >> 8) & 0xFF])
        
    def _build_read_request(self, register: int, count: int = 1) -> bytes:
        """ModBus RTU 読み込み要求を構築（Function Code: 03）"""
        frame = bytearray()
        frame.append(self.slave_id)
        frame.append(0x03)  # Function Code: Read Holding Registers
        frame.append((register >> 8) & 0xFF)
        frame.append(register & 0xFF)
        frame.append((count >> 8) & 0xFF)
        frame.append(count & 0xFF)
        
        crc = self._calculate_crc16(bytes(frame))
        frame.extend(crc)
        
        return bytes(frame)
        
    def _parse_response(self, response: bytes) -> Optional[List[int]]:
        """ModBus RTU レスポンスを解析"""
        if len(response) < 3:
            return None
            
        # CRC検証
        received_crc = response[-2:]
        calculated_crc = self._calculate_crc16(response[:-2])
        
        if received_crc != calculated_crc:
            print("CRC エラー")
            return None
            
        byte_count = response[2]
        register_count = byte_count // 2
        
        values = []
        for i in range(register_count):
            high = response[3 + i * 2]
            low = response[4 + i * 2]
            value = (high << 8) | low
            values.append(value)
            
        return values
        
    def _read_register(self, register: int, count: int = 1) -> Optional[List[int]]:
        """レジスタを読み込む"""
        if not self.serial_port or not self.serial_port.is_open:
            return None
            
        try:
            request = self._build_read_request(register, count)
            self.serial_port.write(request)
            
            response = self.serial_port.read(3 + count * 2 + 2)
            
            if not response:
                print(f"レスポンスなし (レジスタ: 0x{register:04X})")
                return None
                
            return self._parse_response(response)
            
        except Exception as e:
            print(f"通信エラー: {e}")
            return None
            
    def _to_signed_short(self, value: int) -> int:
        """符号なしショートを符号付きに変換"""
        if value >= 0x8000:
            return value - 0x10000
        return value
        
    def read_battery_data(self) -> Optional[SRNEBatteryData]:
        """SRNE蓄電池データを読み込む"""
        try:
            from datetime import datetime
            
            # バッテリー電圧読み込み（0x0101, 0.1V単位）
            battery_volt_regs = self._read_register(self.REG_BATTERY_VOLTAGE, 1)
            if not battery_volt_regs:
                return None
            battery_voltage = battery_volt_regs[0] * 0.1
            
            # バッテリー電流読み込み（0x0102, 0.1A単位、符号付き）
            battery_curr_regs = self._read_register(self.REG_BATTERY_CURRENT, 1)
            if not battery_curr_regs:
                return None
            battery_current = self._to_signed_short(battery_curr_regs[0]) * 0.1
            
            # バッテリーSOC読み込み（0x0100, 1%単位）
            battery_soc_regs = self._read_register(self.REG_BATTERY_SOC, 1)
            battery_soc = battery_soc_regs[0] if battery_soc_regs else 0.0
            
            # 充電電力読み込み（0x010E, 1W単位）
            charge_power_regs = self._read_register(self.REG_CHARGE_POWER, 1)
            charge_power = charge_power_regs[0] if charge_power_regs else 0.0
            
            # 充電状態読み込み（0x010B）
            charge_state_regs = self._read_register(self.REG_CHARGE_STATE, 1)
            charge_state = "不明"
            if charge_state_regs:
                state_code = charge_state_regs[0]
                charge_state = self.CHARGE_STATE_MAP.get(state_code, f"コード{state_code}")
            
            # PV情報読み込み
            pv_voltage = None
            pv_current = None
            pv_power = None
            
            pv_volt_regs = self._read_register(self.REG_PV_VOLTAGE, 1)
            if pv_volt_regs:
                pv_voltage = pv_volt_regs[0] * 0.1
                
            pv_curr_regs = self._read_register(self.REG_PV_CURRENT, 1)
            if pv_curr_regs:
                pv_current = pv_curr_regs[0] * 0.1
                
            pv_power_regs = self._read_register(self.REG_PV_POWER, 1)
            if pv_power_regs:
                pv_power = pv_power_regs[0]
            
            # グリッド情報読み込み
            grid_voltage = None
            grid_current = None
            grid_frequency = None
            
            grid_volt_regs = self._read_register(self.REG_GRID_VOLTAGE, 1)
            if grid_volt_regs:
                grid_voltage = grid_volt_regs[0] * 0.1
                
            grid_curr_regs = self._read_register(self.REG_GRID_CURRENT, 1)
            if grid_curr_regs:
                grid_current = grid_curr_regs[0] * 0.1
                
            grid_freq_regs = self._read_register(self.REG_GRID_FREQUENCY, 1)
            if grid_freq_regs:
                grid_frequency = grid_freq_regs[0] * 0.01
            
            # インバーター出力情報読み込み
            inverter_voltage = None
            inverter_current = None
            inverter_frequency = None
            inverter_power = None
            
            inv_volt_regs = self._read_register(self.REG_INVERTER_VOLTAGE, 1)
            if inv_volt_regs:
                inverter_voltage = inv_volt_regs[0] * 0.1
                
            inv_curr_regs = self._read_register(self.REG_INVERTER_CURRENT, 1)
            if inv_curr_regs:
                inverter_current = inv_curr_regs[0] * 0.1
                
            inv_freq_regs = self._read_register(self.REG_INVERTER_FREQUENCY, 1)
            if inv_freq_regs:
                inverter_frequency = inv_freq_regs[0] * 0.01
                
            inv_power_regs = self._read_register(self.REG_INVERTER_POWER, 1)
            if inv_power_regs:
                inverter_power = inv_power_regs[0]
            
            # 温度読み込み
            temp_dc = None
            temp_ac = None
            temp_tr = None
            
            temp_dc_regs = self._read_register(self.REG_TEMP_DC, 1)
            if temp_dc_regs:
                temp_dc = self._to_signed_short(temp_dc_regs[0]) * 0.1
                
            temp_ac_regs = self._read_register(self.REG_TEMP_AC, 1)
            if temp_ac_regs:
                temp_ac = self._to_signed_short(temp_ac_regs[0]) * 0.1
                
            temp_tr_regs = self._read_register(self.REG_TEMP_TR, 1)
            if temp_tr_regs:
                temp_tr = self._to_signed_short(temp_tr_regs[0]) * 0.1
            
            # 機器状態・負荷率読み込み
            machine_state = None
            load_ratio = None
            
            machine_state_regs = self._read_register(self.REG_MACHINE_STATE, 1)
            if machine_state_regs:
                state_code = machine_state_regs[0]
                machine_state = self.MACHINE_STATE_MAP.get(state_code, f"コード{state_code}")
                
            load_ratio_regs = self._read_register(self.REG_LOAD_RATIO, 1)
            if load_ratio_regs:
                load_ratio = load_ratio_regs[0]
            
            return SRNEBatteryData(
                timestamp=datetime.now().isoformat(),
                battery_voltage=battery_voltage,
                battery_current=battery_current,
                battery_soc=battery_soc,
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
            
        except Exception as e:
            print(f"データ読み込みエラー: {e}")
            return None
