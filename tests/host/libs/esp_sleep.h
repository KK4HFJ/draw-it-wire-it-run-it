// Host stand-in for esp_sleep.h: deep sleep becomes "wait, then run setup() again".
// RTC_DATA_ATTR variables keep their values, as in RTC memory; BOOT (SIGUSR1) wakes early.
#pragma once
#include "Arduino.h"
#define RTC_DATA_ATTR
typedef enum { GPIO_NUM_0 = 0 } gpio_num_t;
typedef enum { ESP_SLEEP_WAKEUP_UNDEFINED = 0, ESP_SLEEP_WAKEUP_EXT0 = 2, ESP_SLEEP_WAKEUP_TIMER = 4 } esp_sleep_wakeup_cause_t;
void esp_sleep_enable_timer_wakeup(uint64_t us);
inline void esp_sleep_enable_ext0_wakeup(gpio_num_t, int) {}
[[noreturn]] void esp_deep_sleep_start_impl();
int esp_sleep_get_wakeup_cause_int();
[[noreturn]] inline void esp_deep_sleep_start() { esp_deep_sleep_start_impl(); }
inline esp_sleep_wakeup_cause_t esp_sleep_get_wakeup_cause() { return (esp_sleep_wakeup_cause_t)esp_sleep_get_wakeup_cause_int(); }
