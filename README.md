# embedded-projects

Small embedded / automotive / EV builds, one a day, built in public.
Automotive electronics and embedded systems engineer — STM32/ESP32, FreeRTOS,
CAN, BLDC/FOC, sensors, hardware bring-up, Industry 4.0/IoT.

Mostly simulations and small tools in Python/C that model the real thing:
signal layouts, motor commutation, battery estimation, shop-floor sims.

## Builds

| Day | Project | What it does |
|---|---|---|
| 1 | [can-decoder-sim](day01-can-decoder-sim/) | Decodes raw CAN frames (engine/battery/TPMS) into rpm, speed, temp, SOC… with a fake bus feeding it |
| 2 | [electronics-lab](day02-electronics-lab/) | Interactive electronics lab game: breadboard, components, 13 microcontrollers, Arduino-style code, live circuit sim |
| 3 | [bldc-foc-sim](day03-bldc-foc-sim/) | BLDC field-oriented control sim: d-q model, speed + current PI loops, load disturbance, live dashboard |
| 4 | [can-error-sim](day04-can-error-sim/) | CAN fault confinement: TEC/REC counters, error-active → error-passive → bus-off, 128x11 recovery, live dashboard |
| 5 | [buck-converter-sim](day05-buck-converter-sim/) | Buck converter: switched model, PI voltage loop, CCM/DCM, ripple, load-step recovery, live dashboard |
| 6 | [battery-soc-sim](day06-battery-soc-sim/) | Battery SOC estimation (BMS): coulomb counting drift vs OCV vs fused estimator, live dashboard |
