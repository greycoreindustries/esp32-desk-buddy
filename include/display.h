// LovyanGFX panel definition for a GC9A01 240x240 round display on VSPI.
#pragma once
#define LGFX_USE_V1
#include <LovyanGFX.hpp>
#include "config.h"

class LGFX : public lgfx::LGFX_Device {
  lgfx::Panel_GC9A01 _panel;
  lgfx::Bus_SPI      _bus;
  lgfx::Light_PWM    _light;
 public:
  LGFX() {
    { auto c = _bus.config();
      c.spi_host   = VSPI_HOST;
      c.spi_mode   = 0;
      c.freq_write = SPI_FREQ_HZ;
      c.freq_read  = 16000000;
      c.spi_3wire  = true;
      c.use_lock   = true;
      c.dma_channel = SPI_DMA_CH_AUTO;
      c.pin_sclk = PIN_TFT_SCLK;
      c.pin_mosi = PIN_TFT_MOSI;
      c.pin_miso = -1;
      c.pin_dc   = PIN_TFT_DC;
      _bus.config(c);
      _panel.setBus(&_bus); }
    { auto c = _panel.config();
      c.pin_cs   = PIN_TFT_CS;
      c.pin_rst  = PIN_TFT_RST;
      c.pin_busy = -1;
      c.panel_width  = 240;
      c.panel_height = 240;
      c.offset_x = 0; c.offset_y = 0;
      c.offset_rotation = 0;
      c.readable   = false;
      c.invert     = true;    // most GC9A01 modules need inversion on
      c.rgb_order  = false;
      c.dlen_16bit = false;
      c.bus_shared = false;
      _panel.config(c); }
#if PIN_TFT_BL >= 0
    { auto c = _light.config();
      c.pin_bl = PIN_TFT_BL;
      c.invert = false;
      c.freq   = 44100;
      c.pwm_channel = 7;
      _light.config(c);
      _panel.setLight(&_light); }
#endif
    setPanel(&_panel);
  }
};
