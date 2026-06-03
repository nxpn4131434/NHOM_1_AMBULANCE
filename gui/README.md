# KT_ROBOT Racing Dashboard

Desktop GUI to control STM32F103C8T6 Bluepill robot car via CH340 USB-UART.

## Quick Start

### 1. Install dependencies
```bash
cd gui
py -m pip install -r requirements.txt
```

### 2. Flash STM32 firmware
Connect ST-Link and run:
```bash
py -m platformio run --target upload
```

### 3. Wire CH340 USB-UART
| CH340 | STM32 |
|-------|-------|
| TX    | PA10 (USART1_RX) |
| RX    | PA9  (USART1_TX) |
| GND   | GND  |

### 4. Launch GUI
```bash
py gui/gui.py
```

### 5. Connect & Control
1. Select the CH340 COM port from dropdown
2. Click **CONNECT**
3. GUI sends PING, expects PONG
4. Use buttons or keyboard (W/A/S/D/Space) to control motors

## UART Protocol

| Command | Response |
|---------|----------|
| `PING` | `PONG` |
| `MOTOR FORWARD/BACKWARD/LEFT/RIGHT/STOP` | `OK` or `LIMIT_STOP` |
| `LED_POWER ON/OFF` | `OK` |
| `LED_MODE ON/OFF` | `OK` |
| `READ ULTRA` | `ULTRA F:25 B:40` |
| `READ ENC` | `ENC E1:120 E2:-35` |
| `READ LIMIT` | `LIMIT L1:0 L2:1 L3:0` |
| `READ ALL` | `ALL F:25 B:40 E1:120 E2:-35 L1:0 L2:1 L3:0` |
| `RST ENC` | `OK` |

## Keyboard Shortcuts
- **W** = Forward, **S** = Backward
- **A** = Left, **D** = Right
- **Space** = Stop

## Pin Map (DO NOT CHANGE)
- Ultrasonic: PB0/PB6 (TRIG), PB7/PB1 (ECHO)
- Encoder: PC14/PA3, PA2/PA8
- Limit: PC15, PA0, PA1
- Motor L298: PA15, PB3, PB4, PB5, PB12, PB13
- LED: PC13, PB14
- UART: PA9 TX, PA10 RX
