from machine import ADC, Pin, PWM, SoftI2C
from time import sleep
from servo import Servo

import dht
from lcd_api import LcdApi
from i2c_lcd import I2cLcd

import ble_library
import bluetooth

# OLED SSD1306은 전원 역결선 소손으로 제외 처리 (오류 방지를 위한 주석 처리)
# import ssd1306
# import framebuf

# 1. 조도 센서 초기화 (CdS Pin 36 - VP)
cds = ADC(Pin(36))
cds.atten(ADC.ATTN_11DB)
cds_flag = 0

# 2. 서보 모터 초기화 (D16 - 2026-07-27 핀맵 적용)
motor = Servo(pin=16)

# 3. 피에조 부저 초기화 (PWM Pin 23)
piezo = PWM(Pin(23))
piezo.duty_u16(0)

# 4. 5V 쿨링팬 제어핀 (D12 - DRV8833 IN1)
fan = Pin(12, Pin.OUT)
fan.value(0)

# 5. 택트 버튼 (D13 - 내부 풀업)
tact_btn = Pin(13, Pin.IN, Pin.PULL_UP)

# 6. Pico 연동 신호선 (D32: A선 출력, D39/VN: B선 입력)
pico_a = Pin(32, Pin.OUT)
pico_a.value(1)  # 평소 HIGH ("생존+재실중" 신호)
pico_b = Pin(39, Pin.IN)

# 부저 멜로디 정의
blindMelody = (524, 659, 784)
melody1 = (784, 784, 880, 880, 784, 784, 659)
melody2 = (523, 523, 784, 784, 880, 880, 784)

# 7. RGB LED 핀 정의 (빨강 Pin 25, 초록 Pin 26, 파랑 Pin 27)
R = Pin(25, Pin.OUT)
G = Pin(26, Pin.OUT)
B = Pin(27, Pin.OUT)

# 8. 정전식 터치 센서 4채널 정의 (D17, D5, D18, D19)
touch1 = Pin(17, Pin.IN)
touch2 = Pin(5, Pin.IN)
touch3 = Pin(18, Pin.IN)
touch4 = Pin(19, Pin.IN)

# 9. DHT11 온습도 센서 초기화 (D2 - 2026-07-27 핀맵 적용)
d = dht.DHT11(Pin(2))

# 10. TV (I2C LCD 16x2) 초기화 (SDA Pin 21, SCL Pin 22, 주소 0x27)
i2c = SoftI2C(sda=Pin(21), scl=Pin(22))
lcd = I2cLcd(i2c, 0x27, 2, 16)
lcd.clear()

# LCD용 커스텀 특수문자 아이콘 정의 (온도계, 물방울)
temp_icon = bytearray([0x04, 0x0A, 0x0A, 0x0E, 0x0E, 0x1F, 0x1F, 0x0E])
humi_icon = bytearray([0x04, 0x04, 0x0A, 0x0A, 0x11, 0x1F, 0x1F, 0x0E])
lcd.custom_char(0, temp_icon)
lcd.custom_char(1, humi_icon)

# 11. BLE 인스턴스 초기화 ('ESP_s' 장치명)
ble = bluetooth.BLE()
p = ble_library.BLESimplePeripheral(ble, "ESP_s529")

# --- OLED 디스플레이 초기화 주석 처리 ---
# oled = SoftI2C(sda=Pin(21), scl=Pin(22))
# display2 = ssd1306.SSD1306_I2C(128, 64, oled)
# display2.fill(0)
# display2.show()

# 블루투스 수신 이벤트 핸들러
def on_rx(v): 
    print("BLE Received:", v)
    
    # '1' 수신 시: LCD에 현재 온습도 표시 및 웹 브라우저로 블루투스 송신
    if v == '1':
        lcd.clear()
        try:
            d.measure()
            temp = str(int(d.temperature()))
            humi = str(int(d.humidity()))
            
            lcd.move_to(0, 0)
            lcd.putchar(chr(0)) # 온도계 아이콘
            lcd.putstr("temp : ")
            lcd.putstr(temp)
            lcd.putstr("C")
            
            lcd.move_to(0, 1)
            lcd.putchar(chr(1)) # 물방울 아이콘
            lcd.putstr("humi : ")
            lcd.putstr(humi)
            lcd.putstr("%")
            
            # 웹 브라우저 대시보드 화면 동기화를 위해 블루투스 송신
            p.send("temp : " + temp + "\n")
            p.send("humi : " + humi + "\n")
        except Exception as e:
            print("DHT11 측정 오류:", e)
        
    # '2' 수신 시: LCD에 조도 센서 측정값 표시 및 웹 브라우저로 송신
    if v == '2':
        lcd.clear()
        cds_value = cds.read()
        lcd.move_to(0, 0)
        lcd.putstr(str(cds_value))
        
        if cds_value > 4000:   
            lcd.move_to(0, 1)
            lcd.putstr("It's dark")
        else:
            lcd.move_to(0, 1)
            lcd.putstr("It's bright")
            
        p.send(str(cds_value) + "\n")

    # '3' 수신 시: LCD 백라이트 켜기
    if v == '3':
        lcd.backlight_on()
        
    # '4' 수신 시: LCD 백라이트 끄기
    if v == '4':
        lcd.backlight_off()
    
    # '5' 수신 시: 멜로디 1 (학교종) 부저 재생
    if v == '5':
        piezo.duty_u16(1000)
        for i in melody1:
            piezo.freq(i)
            sleep(0.5)
        piezo.duty_u16(0) 

    # '6' 수신 시: 멜로디 2 (작은별) 부저 재생
    if v == '6':
        piezo.duty_u16(1000)
        for i in melody2:
            piezo.freq(i)
            sleep(0.5)
        piezo.duty_u16(0) 
    
    # '7' 수신 시: RGB LED 전체 켜기
    if v == '7':
        R.on()
        G.on()
        B.on()        
    
    # '8' 수신 시: RGB LED 전체 끄기
    if v == '8':
        R.off()
        G.off()
        B.off()    
    
    # '9' 수신 시: OLED 소손 대체 - 5V 쿨링팬(D12) 스위칭 제어
    if v == '9':
        # [OLED 기능 주석 처리]
        # with open('img/snoppy.pbm', 'rb') as f:
        #     f.readline()
        #     f.readline()
        #     data = bytearray(f.read())
        # fb = framebuf.FrameBuffer(data, 128, 64, framebuf.MONO_HLSB)
        # display2.invert(0)
        # display2.fill(0)
        # display2.blit(fb, 0, 0)
        # display2.show()
        
        # [대체 기능] 쿨링팬 ON/OFF 토글
        current_state = fan.value()
        fan.value(not current_state)
        print("Cooling Fan state:", not current_state)

# 블루투스 수신 데이터 바인딩
p.on_write(on_rx)

# 메인 무한 루프
while True:
    # 조도 밝기 변화에 따른 모터 및 멜로디 자동 동작
    cds_value = cds.read()
    
    if cds_value > 4000 and cds_flag == 1:
        piezo.duty_u16(1000)
        for i in blindMelody:
            piezo.freq(i)
            sleep(0.3)
        piezo.duty_u16(0) 
        motor.move(180)
        cds_flag = 0       
        
    elif cds_value <= 4000 and cds_flag == 0:
        motor.move(90)
        cds_flag = 1 
        
    # 터치 센서 접촉 감지에 따른 실시간 LED 점등 스위칭
    if touch1.value():
        print("Touch 1 pressed")
        R.on()
        G.off()
        B.off()
        
    elif touch2.value():
        print("Touch 2 pressed")
        R.on()
        G.on()
        B.off()
    
    elif touch3.value():
        print("Touch 3 pressed")
        R.on()
        G.off()
        B.on()
        
    elif touch4.value():
        print("Touch 4 pressed")
        R.off()
        G.off()
        B.off()

    sleep(0.5)