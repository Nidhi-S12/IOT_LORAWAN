"""
launcher_abp.py - LoRaWAN ABP IoT Prototype 
"""

import time
import uos
import ujson
import machine
from machine import Pin
import dht
from cayennelpp import LppFrame
from LoRaWANHandler import LoRaWANHandler
import random

# Constants
LOG_FILE = 'logging.log'
FCNT_FILE = 'fcnt.json'
DHT_PIN = 22
MAX_READ_ATTEMPTS = 10
NUM_UPLINKS = 5
G1_FREQ_INDICES = [0, 1, 2]
DIGIT_SUM = 37

def setup_logging():
    """Delete existing log, create new empty one."""
    try:
        uos.stat(LOG_FILE)
        uos.remove(LOG_FILE)
    except OSError:
        pass
    try:
        with open(LOG_FILE, 'w') as f:
            f.write('')
    except OSError as e:
        raise OSError(f"Failed to setup {LOG_FILE}: {e}")

def log(message):
    """Append timestamped message to log."""
    try:
        timestamp = str(time.time())
        log_line = f"{timestamp}: {message}\n"
        with open(LOG_FILE, 'a') as f:
            f.write(log_line)
    except OSError as e:
        print(f"Log append failed: {e}. Message: {message}")

def read_config():
    """Parse config.txt, validate, convert hex to ints."""
    config_file = 'config.txt'
    try:
        with open(config_file, 'r') as f:
            json_str = f.read()
    except OSError as e:
        log(f"Cannot open/read {config_file}: {e}")
        raise SystemExit(f"Config file missing: {e}")

    try:
        config = ujson.loads(json_str)
    except (ValueError, OSError) as e:
        log(f"Invalid JSON: {e}")
        raise SystemExit(f"Config parse failed: {e}")

    required_sections = {'LoRa', 'LoRaWAN_ABP'}
    missing_sections = required_sections - set(config.keys())
    if missing_sections:
        log(f"Missing sections: {missing_sections}")
        raise SystemExit(f"Missing sections: {missing_sections}")

    lora = config['LoRa']
    required_lora = {'Freq', 'SF', 'BW', 'CR'}
    missing_lora = required_lora - set(lora.keys())
    if missing_lora:
        log(f"Missing LoRa keys: {missing_lora}")
        raise SystemExit(f"Missing LoRa keys: {missing_lora}")

    abp = config['LoRaWAN_ABP']
    required_abp = {'DevAddr', 'NwkSKey', 'AppSKey'}
    missing_abp = required_abp - set(abp.keys())
    if missing_abp:
        log(f"Missing ABP keys: {missing_abp}")
        raise SystemExit(f"Missing ABP keys: {missing_abp}")

    hex_keys = ['DevAddr', 'NwkSKey', 'AppSKey']
    for key in hex_keys:
        hex_list = abp[key]
        try:
            abp[key] = [int(s, 16) for s in hex_list] 
        except ValueError as e:
            log(f"Invalid hex in {key}: {e}")
            raise SystemExit(f"Hex convert failed: {e}")

    log("Config loaded successfully (big-endian keys for MIC)")
    return config

def read_dht11():
    """Read DHT11 up to 10 times, return (temp, hum)."""
    dht_sensor = dht.DHT11(Pin(DHT_PIN))
    for attempt in range(MAX_READ_ATTEMPTS):
        try:
            dht_sensor.measure()
            temp = dht_sensor.temperature()
            hum = dht_sensor.humidity()
            if temp is not None and hum is not None:
                log(f"DHT11: temp={temp}°C, hum={hum}%")
                return temp, hum
        except Exception as e:
            log(f"DHT11 attempt {attempt+1} failed: {e}")
        time.sleep(2)

    log("DHT11 failed after 10 attempts")
    raise OSError("Sensor unavailable after 10 reads")

def create_cayenne_lpp(temp, hum):
    """Create Cayenne LPP payload."""
    try:
        frame = LppFrame()
        frame.add_temperature(1, temp)
        frame.add_humidity(2, hum)
        frame.add_digital_output(3, DIGIT_SUM)
        payload = frame.to_bytes()
        log(f"Cayenne LPP: {len(payload)} bytes")
        return payload
    except Exception as e:
        log(f"Cayenne LPP failed: {e}")
        raise

def load_fcnt():
    """Load FCntUp from JSON, return 0 if missing."""
    try:
        with open(FCNT_FILE, 'r') as f:
            data = ujson.load(f)
            fcnt_up = data.get('fcnt_up', 0)
            log(f"Loaded FCntUp: {fcnt_up}")
            return fcnt_up
    except OSError:
        log("No FCnt file, starting at 0")
        return 0

def save_fcnt(fcnt):
    """Save FCntUp to JSON."""
    with open(FCNT_FILE, 'w') as f:
        ujson.dump({'fcnt_up': fcnt}, f)
    log(f"Saved FCntUp: {fcnt}")

def reset_fcnt():
    """Reset FCntUp to 0 (sync with TTN console)."""
    with open(FCNT_FILE, 'w') as f:
        ujson.dump({'fcnt_up': 0}, f)
    log("FCntUp reset to 0")

def setup_lora(config):
    """Initialize LoRaWAN ABP, configure for R_b=1760 bps."""
    try:
        abp = config['LoRaWAN_ABP']
        DevAddr = abp['DevAddr']
        NwkSKey = abp['NwkSKey']
        AppSKey = abp['AppSKey']

        lorawan = LoRaWANHandler(True)
        lorawan.setDevAddr(DevAddr)
        lorawan.setNwkSKey(NwkSKey)
        lorawan.setAppSKey(AppSKey)

        print("Initializing LoRa...")
        lorawan.start()
        print("LoRa initialized")
        log("LoRa initialized")

        lorawan._SXRadio.setOutputPower(22)
        time.sleep(1)

        lorawan.setDR(3)  # SF9, BW125
        lorawan.setCodingRate(5)  # CR 4/5

        lora_config = config['LoRa']
        sf = lora_config['SF']
        bw_khz = lora_config['BW']
        cr = lora_config['CR']
        bw_hz = bw_khz * 1000
        symbol_rate = bw_hz / (2 ** sf)
        uncoded_rate = sf * symbol_rate
        r_b = uncoded_rate * (4 / (4 + cr))
        
        print(f"LoRa: SF={sf}, BW={bw_khz}kHz, CR=4/{4+cr}")
        print(f"R_b = {r_b:.2f} bps (target: 1760)")
        log(f"LoRa modulation: SF={sf}, BW={bw_khz}kHz, R_b={r_b:.2f}bps")

        frame_counter = load_fcnt()
        lorawan.setTxFcnt(frame_counter)
        print(f"Starting FCntUp: {frame_counter}")

        return lorawan, frame_counter
    except Exception as e:
        log(f"LoRa setup failed: {e}")
        raise

def main():
    """Main execution."""
    try:
        setup_logging()
        log("Script started")

        config = read_config()
        reset_fcnt()  # Sync with TTN reset to 0
        lorawan, frame_counter = setup_lora(config)

        print("\n=== Starting 5 confirmed uplinks ===")
        print("Fresh DHT11 read per uplink, random G1 frequencies, 60s delays\n")
        log("Starting 5 confirmed uplinks")

        success_count = 0
        
        for send_num in range(1, NUM_UPLINKS + 1):
            try:
                # Fresh sensor read per uplink
                temp, hum = read_dht11()
                payload = create_cayenne_lpp(temp, hum)

                # Random G1 frequency
                freq_index = random.choice(G1_FREQ_INDICES)
                freq_mhz = config['LoRa']['Freq'][freq_index]
                
                lorawan.setFrequency(freq_index)
                lorawan.setDR(3)
                
                print(f"--- Uplink {send_num}/5 ---")
                print(f"Freq: index {freq_index} ({freq_mhz} MHz)")
                print(f"Payload: {len(payload)} bytes")
                print(f"FCntUp: {frame_counter}")
                
                # Set FCntUp before send
                lorawan.setTxFcnt(frame_counter)
                time.sleep(1)
                
                # Send confirmed
                send_return = lorawan.send(payload, True)
                tx_done = lorawan.hasTXDone()
                
                print(f"TX done: {tx_done}, ACK: {send_return}")
                
                if tx_done:
                    # Increment and save immediately
                    frame_counter += 1
                    save_fcnt(frame_counter)
                    success_count += 1
                    
                    status = "SUCCESS (TX+ACK)" if send_return else "SUCCESS (TX, no ACK)"
                    log(f"Uplink {send_num} {status}: freq_idx={freq_index}, FCntUp={frame_counter-1}")
                    print(f"Status: {status}")
                else:
                    log(f"Uplink {send_num} FAILED: no TX")
                    print("Status: FAILED")
                
                # Handle downlink
                if lorawan.hasRXDone():
                    if not lorawan.hasRXError():
                        mac_payload = lorawan.getMACPayload()
                        if mac_payload:
                            payload_hex = ' '.join(f'{b:02x}' for b in mac_payload)
                            log(f"Downlink MAC payload: {len(mac_payload)} bytes, {payload_hex}")
                            print(f"Downlink: MAC payload logged")
                        else:
                            log("Downlink: no MAC payload")
                            print("Downlink: no MAC payload")
                    else:
                        log("Downlink: error")
                        print("Downlink: error")
                else:
                    log("No downlink")
                
                print(f"--- Uplink {send_num}/5 complete ---\n")
                
            except (OSError, Exception) as e:
                log(f"Uplink {send_num} error: {e}")
                print(f"Uplink {send_num} error: {e}\n")
            
            if send_num < NUM_UPLINKS:
                print("Waiting 60s...")
                time.sleep(60)

        print(f"\n=== Summary ===")
        print(f"Successful transmissions: {success_count}/5")
        print(f"Final FCntUp: {frame_counter}")
        print("Check TTN Console Live Data for uplinks")
        log(f"Transmission complete: {success_count}/5 successful, final FCntUp={frame_counter}")

    except (OSError, SystemExit) as e:
        log(f"Fatal error: {e}")
        print(f"Terminated: {e}")
    except Exception as e:
        log(f"Unexpected error: {e}")
        print(f"Unexpected: {e}")

if __name__ == '__main__':
    main()