#include "settings.hpp"

#include "nvs.h"
#include "nvs_flash.h"

namespace {
constexpr uint32_t VERSION = 1;  // увеличить при изменении Calibration, SavedPose или TouchCalib
nvs_handle_t handle = 0;

template <typename T>
struct Record {
  uint32_t version;
  T value;
};

template <typename T>
bool loadRecord(const char* key, T& value) {
  Record<T> record;
  size_t size = sizeof(record);
  if (!handle || nvs_get_blob(handle, key, &record, &size) != ESP_OK) return false;
  if (size != sizeof(record) || record.version != VERSION) return false;
  value = record.value;
  return true;
}

template <typename T>
bool saveRecord(const char* key, const T& value) {
  Record<T> record = {};
  record.version = VERSION;
  record.value = value;
  return handle && nvs_set_blob(handle, key, &record, sizeof(record)) == ESP_OK && nvs_commit(handle) == ESP_OK;
}
}  // namespace

bool settings::begin() {
  esp_err_t error = nvs_flash_init();
  if (error == ESP_ERR_NVS_NO_FREE_PAGES || error == ESP_ERR_NVS_NEW_VERSION_FOUND) {
    error = nvs_flash_erase() == ESP_OK ? nvs_flash_init() : ESP_FAIL;
  }
  return error == ESP_OK && nvs_open("roboarm", NVS_READWRITE, &handle) == ESP_OK;
}

bool settings::load(Calibration& calibration) { return loadRecord("calibration", calibration); }
bool settings::save(const Calibration& calibration) { return saveRecord("calibration", calibration); }
bool settings::load(SavedPose& pose) { return loadRecord("pose", pose); }
bool settings::save(const SavedPose& pose) { return saveRecord("pose", pose); }
bool settings::load(TouchCalib& touch) { return loadRecord("touch", touch); }
bool settings::save(const TouchCalib& touch) { return saveRecord("touch", touch); }
