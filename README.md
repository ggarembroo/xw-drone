# XW-Drone (ESP32-S3, прошивка v5.5.4): фикс зависания калибровки гироскопа с камерой

## Проблема
С подключённым шлейфом камеры OV3660 дрон зависал на `STAB: Wait for sensor calibration...`:
`bias->variance.x/y/z` скакали от десятков тысяч до сотен миллионов (порог 5000),
`isBiasValueFound!` не появлялся, команды не исполнялись. Без камеры всё работало.

Причина: шина I2C0 гироскопа MPU6050 (GPIO10/11) работала на 400 кГц с выключенными
внутренними pull-up; в логе было `Please check pull-up resistances...`. Камера/шлейф
создавали помехи/просадки, I2C-чтения возвращали битые отсчёты, и дисперсия гироскопа
взлетала. Порог поднимать нельзя — в bias попадёт мусор (переворот).

## Что изменено в прошивке (бинарный патч app0, без пересборки)
В структуре `sensorsBusDef` (DROM, vaddr `0x3c0db218`, app offset `0x1b218`):
- `i2cClockSpeed` (offset +4): `400000` → `200000` (0x61a80 → 0x30d40);
- `enableInternalPullup` (offset +16): `0` → `1`.

Патч пересобран через `esptool` `ESP32S3FirmwareImage` (обновлены checksum и SHA256).
Файлы:
- `backup/xw_drone_full_8MB.bin` — исходный полный дамп флеша (8 МБ);
- `backup/xw_patch1_i2c200k_pullup.bin` — пропатченный app0 (1 133 456 байт);
- `backup/xw_patch1_full8MB.bin` — полный образ с патчем (app0 по 0x10000).

Заливка только app0 (порт COM8, ESP32-S3 native USB):
```powershell
$env:PYTHONPATH='C:\Users\sapog\drone_fresh\tools\esp_tool'
python -m esptool --chip esp32s3 --port COM8 --baud 460800 `
  --before usb-reset --after watchdog-reset `
  write-flash 0x10000 'C:\Users\sapog\drone_fresh\xw-drone\backup\xw_patch1_i2c200k_pullup.bin'
```
Откат: записать `backup/xw_drone_full_8MB.bin` по адресу `0x0`.

## Проверка после патча (камера подключена)
Три перезагрузки подряд:
- boot 1: variance `573/595/1616` → `isBiasValueFound!` → `STAB: Ready to fly.` (7820 мс);
- boot 2: первый интервал `71895/44710/33783`, затем `477/547/593` → `Ready to fly.` (7796 мс);
- boot 3: `525/558/604` → `Ready to fly.` (6782 мс).
Камера при этом инициализируется: `Detected OV3660 camera`, `cam config ok`.

Важно: проверка была на земле по логу, реальный полёт ещё не выполнялся.
Перед первым запуском снять винты, убедиться в отсутствии самопроизвольного вращения
моторов и прогнать штатную проверку через веб-интерфейс.

## Состав репозитория
- `README.md` — этот отчёт;
- `make_patch.py` — воспроизводимо пересобирает пропатченный app0 из исходного дампа
  (`PYTHONPATH=.../tools/esp_tool python make_patch.py`);
- `backup/` — исходный дамп, пропатченный app0, полный 8 МБ образ и `SHA256SUMS.txt`;
- `sources/` — снапшоты публичных родственных проектов (не исходник v5.5.4):
  - `chnoorlee-ESP32/` — <https://github.com/chnoorlee/ESP32-> (старый Arduino XW-Drone);
  - `Bminh2005-guide/` — <https://github.com/Bminh2005/XinWei-E1-ESP32-Drone-Guide>;
  - `docs-site/` — <https://github.com/maggo1404/ESP32-Mini-Drone-Kit-Documentation>.

Исходный upstream, использованный как справочник по архитектуре:
<https://github.com/espressif/esp-drone>. Исходников именно XW-Drone v5.5.4
(ESP-IDF, сборка Sep 25 2026) в публичном доступе не найдено.

SHA256:
- `xw_drone_full_8MB.bin` — `AB6A317E7373D85BD211DA6F066A562FB272ED83721293B7152AE36B9E813CFF`;
- `xw_patch1_i2c200k_pullup.bin` — `C8EDD768A39163AA1B9F1B902F0A60682F60D18179121B4810CC3A149372F223`;
- `xw_patch1_full8MB.bin` — `C6F395FB298020D95817B8FA39BDAC76B9A94B829328210783DCAE83C35F7259`.

## Для PR в исходники (когда/если найден репозиторий этой версии)
В `components/drivers/i2c_bus/i2c_drv.c` (архитектура ESP-Drone):
```c
#define I2C_DEFAULT_SENSORS_CLOCK_SPEED 200000
static const I2cDef sensorBusDef = {
    ...
    .enableInternalPullup = true,
};
```
Дополнительно по-хорошему нужны внешние pull-up 2.2–4.7 кОм на SDA/SCL MPU6050
и экранирование/укорачивание шлейфа камеры. Точный исходник XW-Drone v5.5.4
(ESP-IDF, Sep 25 2026) в публичных репозиториях пока не найден; публичный
`01studio-lab/pyDrone` и старый Arduino XW-Drone — другое железо/прошивка.
