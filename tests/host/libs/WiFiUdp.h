// Host stand-in for the ESP32 WiFiUDP class: real UDP sockets on 127.0.0.1.
// udp.begin(port) listens on FAKE_UDP_PORT if set; beginPacket(host, port) for a trap
// goes to FAKE_TRAP_HOST:FAKE_TRAP_PORT if set, so tests needn't use 161/162.
#pragma once
#include "WiFi.h"
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <vector>
class WiFiUDP {
 public:
  uint8_t begin(uint16_t port) {
    if (getenv("FAKE_UDP_PORT")) port = atoi(getenv("FAKE_UDP_PORT"));
    _fd = socket(AF_INET, SOCK_DGRAM, 0);
    sockaddr_in sa{}; sa.sin_family = AF_INET; sa.sin_port = htons(port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(_fd, (sockaddr *)&sa, sizeof sa)) { perror("udp bind"); exit(1); }
    fcntl(_fd, F_SETFL, O_NONBLOCK);
    return 1;
  }
  int parsePacket() {
    sockaddr_in from{}; socklen_t fl = sizeof from;
    uint8_t b[2048];
    ssize_t n = recvfrom(_fd, b, sizeof b, 0, (sockaddr *)&from, &fl);
    if (n <= 0) return 0;
    _rx.assign(b, b + n); _rpos = 0;
    _rip = IPAddress(ntohl(from.sin_addr.s_addr)); _rport = ntohs(from.sin_port);
    return (int)n;
  }
  int read(uint8_t *buf, size_t len) {
    size_t n = std::min(len, _rx.size() - _rpos); memcpy(buf, _rx.data() + _rpos, n); _rpos += n; return (int)n;
  }
  void flush() { _rx.clear(); _rpos = 0; }
  void clear() { flush(); }
  IPAddress remoteIP() { return _rip; }
  uint16_t remotePort() { return _rport; }
  int beginPacket(IPAddress ip, uint16_t port) { _to = ip.addr; _toPort = port; _tx.clear(); return 1; }
  int beginPacket(const char *host, uint16_t port) {
    if (getenv("FAKE_TRAP_HOST")) host = getenv("FAKE_TRAP_HOST");
    if (getenv("FAKE_TRAP_PORT")) port = atoi(getenv("FAKE_TRAP_PORT"));
    _to = ntohl(inet_addr(host)); _toPort = port; _tx.clear(); return 1;
  }
  size_t write(const uint8_t *b, size_t n) { _tx.insert(_tx.end(), b, b + n); return n; }
  int endPacket() {
    sockaddr_in sa{}; sa.sin_family = AF_INET; sa.sin_port = htons(_toPort); sa.sin_addr.s_addr = htonl(_to);
    int fd = _fd >= 0 ? _fd : socket(AF_INET, SOCK_DGRAM, 0);
    return sendto(fd, _tx.data(), _tx.size(), 0, (sockaddr *)&sa, sizeof sa) > 0;
  }
 private:
  int _fd = -1; std::vector<uint8_t> _rx, _tx; size_t _rpos = 0;
  IPAddress _rip; uint16_t _rport = 0; uint32_t _to = 0; uint16_t _toPort = 0;
};
