// Host stand-in for emelianov's modbus-esp8266 ModbusIP: same names, a real Modbus TCP
// server (port from GW_PORT, default 5502) answering FC 1, 3, 5, 6, 15, 16.
#pragma once
#include "Arduino.h"
#include <map>
#include <vector>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <errno.h>
class ModbusIP {
 public:
  void server(uint16_t = 502) {
    int port = getenv("GW_PORT") ? atoi(getenv("GW_PORT")) : 5502;
    _ls = socket(AF_INET, SOCK_STREAM, 0); int one = 1;
    setsockopt(_ls, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    sockaddr_in sa{}; sa.sin_family = AF_INET; sa.sin_port = htons(port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(_ls, (sockaddr *)&sa, sizeof sa) || listen(_ls, 4)) { perror("bind"); exit(1); }
    fcntl(_ls, F_SETFL, O_NONBLOCK);
  }
  bool addHreg(uint16_t o, uint16_t v = 0, uint16_t n = 1) { for (int i = 0; i < n; i++) _h[o + i] = v; return true; }
  bool Hreg(uint16_t o, uint16_t v) { if (!_h.count(o)) return false; _h[o] = v; return true; }
  uint16_t Hreg(uint16_t o) { return _h.count(o) ? _h[o] : 0; }
  bool addCoil(uint16_t o, bool v = false, uint16_t n = 1) { for (int i = 0; i < n; i++) _c[o + i] = v; return true; }
  bool Coil(uint16_t o, bool v) { if (!_c.count(o)) return false; _c[o] = v; return true; }
  bool Coil(uint16_t o) { return _c.count(o) ? _c[o] : false; }
  void task() {
    int c = accept(_ls, nullptr, nullptr);
    if (c >= 0) { fcntl(c, F_SETFL, O_NONBLOCK); _cl.push_back({c, {}}); }
    for (size_t k = 0; k < _cl.size(); k++) {
      uint8_t b[512]; ssize_t n = recv(_cl[k].fd, b, sizeof b, 0);
      if (n == 0 || (n < 0 && errno != EAGAIN)) { close(_cl[k].fd); _cl.erase(_cl.begin() + k--); continue; }
      if (n > 0) _cl[k].in.insert(_cl[k].in.end(), b, b + n);
      auto &in = _cl[k].in;
      while (in.size() >= 8 && in.size() >= 6u + (in[4] << 8 | in[5])) {
        size_t len = 6 + (in[4] << 8 | in[5]);
        std::vector<uint8_t> req(in.begin(), in.begin() + len); in.erase(in.begin(), in.begin() + len);
        std::vector<uint8_t> pdu = handle(req.data() + 7, len - 7);
        std::vector<uint8_t> out(req.begin(), req.begin() + 7);
        out[4] = (pdu.size() + 1) >> 8; out[5] = (pdu.size() + 1) & 0xFF;
        out.insert(out.end(), pdu.begin(), pdu.end());
        send(_cl[k].fd, out.data(), out.size(), MSG_NOSIGNAL);
      }
    }
  }
 private:
  struct Client { int fd; std::vector<uint8_t> in; };
  int _ls = -1; std::vector<Client> _cl; std::map<uint16_t, uint16_t> _h; std::map<uint16_t, bool> _c;
  std::vector<uint8_t> err(uint8_t fc, uint8_t code) { return {(uint8_t)(fc | 0x80), code}; }
  std::vector<uint8_t> handle(const uint8_t *p, size_t n) {
    uint8_t fc = p[0]; uint16_t a = p[1] << 8 | p[2], q = p[3] << 8 | p[4];
    if (fc == 3) {
      std::vector<uint8_t> r = {3, (uint8_t)(2 * q)};
      for (int i = 0; i < q; i++) { if (!_h.count(a + i)) return err(fc, 2); r.push_back(_h[a + i] >> 8); r.push_back(_h[a + i] & 0xFF); }
      return r;
    }
    if (fc == 1) {
      std::vector<uint8_t> r = {1, (uint8_t)((q + 7) / 8)}; r.resize(2 + (q + 7) / 8, 0);
      for (int i = 0; i < q; i++) { if (!_c.count(a + i)) return err(fc, 2); if (_c[a + i]) r[2 + i / 8] |= 1 << (i % 8); }
      return r;
    }
    if (fc == 6) { if (!_h.count(a)) return err(fc, 2); _h[a] = q; return std::vector<uint8_t>(p, p + 5); }
    if (fc == 5) { if (!_c.count(a)) return err(fc, 2); _c[a] = (q == 0xFF00); return std::vector<uint8_t>(p, p + 5); }
    if (fc == 16) { for (int i = 0; i < q; i++) { if (!_h.count(a + i)) return err(fc, 2); _h[a + i] = p[6 + 2 * i] << 8 | p[7 + 2 * i]; } return std::vector<uint8_t>(p, p + 5); }
    if (fc == 15) { for (int i = 0; i < q; i++) { if (!_c.count(a + i)) return err(fc, 2); _c[a + i] = (p[6 + i / 8] >> (i % 8)) & 1; } return std::vector<uint8_t>(p, p + 5); }
    return err(fc, 1);
  }
};
