# IoT-LoRaWAN Project

## Overview

This repository contains a Python implementation of LoRaWAN protocol utilities and SX126x radio driver wrappers for MicroPython/Pycom platforms, developed for an IoT system in which the goal is to build a working LoRaWAN communication stack.

- `LoRaWAN/` contains packet and cryptography handling for LoRaWAN (Join Request/Accept, Data payload, MIC, key derivation).
- `radio/` contains SX126x radio classes (`SX1261`, `SX1262`, `SX1268`) plus shared low-level functions.
- `cayennelpp/` contains Cayenne LPP (Low Power Payload) encoding/decoding.
- `launcher_abp.py` demonstrates an ABP (Activation by Personalization) launch script that uses the protocol stack.

## Structure

- `LoRaWAN/AES_CMAC.py` - AES-CMAC implementation used for MIC and key generation.
- `LoRaWAN/FHDR.py` - Frame header parsing and building.
- `LoRaWAN/MHDR.py` - Message header utilities.
- `LoRaWAN/MacPayload.py` - Data/MAC payload helper.
- `LoRaWAN/PhyPayload.py` - Physical payload packing/unpacking.
- `LoRaWAN/JoinRequestPayload.py` - Join request payload encoding/decoding.
- `LoRaWAN/JoinAcceptPayload.py` - Join accept payload operations (decrypt/encrypt, key derivation).
- `LoRaWAN/DataPayload.py` - Data packet payload, MIC precomputation, encryption/decryption.
- `LoRaWAN/Direction.py` - Uplink/Downlink direction constants.
- `LoRaWAN/MalformedPacketException.py` - Packet validation exceptions.

- `radio/_sx126x.py` - helpers and compatibility functions (sleep, assert, yield, device IDs).
- `radio/sx126x.py` - base class with common methods (settings, state, modulation, IRQ handling).
- `radio/sx1261.py`, `radio/sx1262.py`, `radio/sx1268.py` - board-specific subclasses for those variants.

- `cayennelpp/lpp_type.py` - CayenneLPP type IDs and constant definitions.
- `cayennelpp/lpp_frame.py` - frame parse/build for LPP data.
- `cayennelpp/lpp_data.py` - helpers to generate sensor data payloads.
- `cayennelpp/lpp_util.py` - endian and encoding utilities.

## Quick Start

1. Install MicroPython or the target board runtime.
2. Copy the repository files to the device filesystem.
3. Configure LoRa parameters in `launcher_abp.py` (devaddr, nwkSKey, appSKey, freq, sf).
4. Run `launcher_abp.py` on the device; this should send/receive encrypted LoRaWAN frames via the radio driver.

## Usage

- For raw LoRaWAN packet manipulation, instantiate payload classes:
  - `JoinRequestPayload().create(...)`
  - `JoinAcceptPayload().decrypt_payload(...)`
  - `DataPayload().set_payload(...)` and `DataPayload().compute_mic(...)`

- For radio operations:
  - `from radio.sx1262 import SX1262`
  - `radio = SX1262(cs, irq, rst, gpio)`
  - `radio.begin(freq=868.3, bw=125, sf=9)`
  - `radio.send(bytes(payload))`
  - `radio.recv()`

- For Cayenne LPP sensor frames:
  - `from cayennelpp.lpp_frame import CayenneLPP`
  - `frame = CayenneLPP(); frame.add_temperature(1, 21.0)`



## Notes

- The code targets embedded MicroPython hardware and may depend on platform-specific GPIO/spi APIs.
- This includes both OTAA (Join procedure) and ABP (pre-shared keys) functions.





