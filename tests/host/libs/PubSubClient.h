// Host stand-in for PubSubClient (Nick O'Leary), backed by the real libmosquitto,
// so ESP32 MQTT sketches run on the PC against a real broker. Link with
// -l:libmosquitto.so.1 (no headers needed: the few C calls are declared here).
// The broker host and port in the sketch are replaced by FAKE_MQTT_HOST/FAKE_MQTT_PORT
// when set, and the login by FAKE_MQTT_USER/FAKE_MQTT_PASS.
#pragma once
#include "Arduino.h"
#include "WiFi.h"
#include <functional>
#include <string>
#include <unistd.h>

extern "C" {
struct mosquitto;
struct mosquitto_message { int mid; char *topic; void *payload; int payloadlen; int qos; bool retain; };
int mosquitto_lib_init(void);
struct mosquitto *mosquitto_new(const char *id, bool clean_session, void *obj);
int mosquitto_username_pw_set(struct mosquitto *m, const char *u, const char *p);
int mosquitto_will_set(struct mosquitto *m, const char *topic, int len, const void *payload, int qos, bool retain);
int mosquitto_tls_set(struct mosquitto *m, const char *cafile, const char *capath, const char *certfile, const char *keyfile, int (*pw)(char *, int, int, void *));
int mosquitto_connect(struct mosquitto *m, const char *host, int port, int keepalive);
int mosquitto_publish(struct mosquitto *m, int *mid, const char *topic, int len, const void *payload, int qos, bool retain);
int mosquitto_subscribe(struct mosquitto *m, int *mid, const char *sub, int qos);
int mosquitto_disconnect(struct mosquitto *m);
void mosquitto_destroy(struct mosquitto *m);
int mosquitto_loop(struct mosquitto *m, int timeout, int max_packets);
void mosquitto_message_callback_set(struct mosquitto *m, void (*cb)(struct mosquitto *, void *, const struct mosquitto_message *));
}


class PubSubClient {
 public:
  typedef void (*Callback)(char *, uint8_t *, unsigned int);
  explicit PubSubClient(WiFiClient &c) : net_(&c) {}
  void setServer(const char *h, int p) { host_ = h; port_ = p; }
  void setCallback(Callback cb) { cb_ = cb; }
  bool connect(const char *id, const char *user, const char *pass,
               const char *willTopic, int willQos, bool willRetain, const char *willMsg) {
    mosquitto_lib_init();
    if (m_) disconnect();
    m_ = mosquitto_new(id, true, this);
    if (!m_) return false;
    const char *u = getenv("FAKE_MQTT_USER") ? getenv("FAKE_MQTT_USER") : user;
    const char *p = getenv("FAKE_MQTT_PASS") ? getenv("FAKE_MQTT_PASS") : pass;
    if (u && *u) mosquitto_username_pw_set(m_, u, p);
    if (willTopic) mosquitto_will_set(m_, willTopic, (int)strlen(willMsg), willMsg, willQos, willRetain);
    mosquitto_message_callback_set(m_, &PubSubClient::onMsg);
    if (net_->ca_) {                                   // WiFiClientSecure: TLS, checked against the CA
      char path[] = "/tmp/sketch_ca_XXXXXX";
      int fd = mkstemp(path);
      if (fd < 0 || write(fd, net_->ca_, strlen(net_->ca_)) < 0) return false;
      close(fd);
      ca_copy_ = path;                                 // libmosquitto reads it at connect: removed in disconnect()
      if (mosquitto_tls_set(m_, path, nullptr, nullptr, nullptr, nullptr) != 0) return false;
    }
    const char *h = getenv("FAKE_MQTT_HOST") ? getenv("FAKE_MQTT_HOST") : host_;
    int port = getenv("FAKE_MQTT_PORT") ? atoi(getenv("FAKE_MQTT_PORT")) : port_;
    connected_ = mosquitto_connect(m_, h, port, 10) == 0;
    for (int i = 0; connected_ && i < 5; i++) mosquitto_loop(m_, 50, 1);   // CONNACK
    return connected_;
  }
  bool connect(const char *id, const char *user, const char *pass) {
    return connect(id, user, pass, nullptr, 0, false, nullptr);
  }
  void disconnect() {
    if (m_) { if (connected_) { mosquitto_disconnect(m_); mosquitto_loop(m_, 50, 1); } mosquitto_destroy(m_); }
    m_ = nullptr; connected_ = false;
    if (!ca_copy_.empty()) { unlink(ca_copy_.c_str()); ca_copy_.clear(); }
  }
  bool connected() { return connected_; }
  bool publish(const char *t, const char *msg, bool retain = false) {
    return connected_ && mosquitto_publish(m_, nullptr, t, (int)strlen(msg), msg, 0, retain) == 0;
  }
  bool subscribe(const char *t) { return connected_ && mosquitto_subscribe(m_, nullptr, t, 0) == 0; }
  void loop() {
    if (connected_ && mosquitto_loop(m_, 0, 1) != 0) connected_ = false;
  }

 private:
  static PubSubClient *self() { return instance_; }
  static void onMsg(struct mosquitto *, void *obj, const struct mosquitto_message *msg) {
    PubSubClient *me = static_cast<PubSubClient *>(obj);
    if (me->cb_) me->cb_(msg->topic, (uint8_t *)msg->payload, (unsigned int)msg->payloadlen);
  }
  static inline PubSubClient *instance_ = nullptr;
  WiFiClient *net_;
  std::string ca_copy_;
  const char *host_ = "localhost";
  int port_ = 1883;
  Callback cb_ = nullptr;
  struct mosquitto *m_ = nullptr;
  bool connected_ = false;
};
