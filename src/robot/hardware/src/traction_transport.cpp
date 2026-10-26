#include "dgbot_hardware/traction.hpp"

#include <arpa/inet.h>
#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <modbus/modbus.h>
#include <poll.h>
#include <stdexcept>
#include <sys/socket.h>
#include <unistd.h>

namespace dgbot_hardware::traction
{
struct TractionTcp::Impl
{
  Policy policy;
  modbus_t * context{};
};
TractionTcp::TractionTcp(const Policy & p) : impl_(std::make_unique<Impl>())
{
  validate(p);  // Before socket allocation, including direct API callers.
  impl_->policy = p; impl_->context = modbus_new_tcp(p.host.c_str(), p.port);
  if (!impl_->context) {throw std::runtime_error("Cannot allocate traction transport");}
  const auto micros = static_cast<std::uint32_t>(p.io_timeout * 1e6);
  if (modbus_set_slave(impl_->context, p.unit_id) != 0 ||
    modbus_set_response_timeout(impl_->context, micros / 1000000, micros % 1000000) != 0 ||
    modbus_set_byte_timeout(impl_->context, 0, 0) != 0)
  {modbus_free(impl_->context); throw std::runtime_error("Cannot bound traction transport");}
}
TractionTcp::~TractionTcp() {close(); modbus_free(impl_->context);}
void TractionTcp::close()
{
  if (modbus_get_socket(impl_->context) >= 0) {
    modbus_close(impl_->context); modbus_set_socket(impl_->context, -1);
  }
}
void TractionTcp::connect()
{
  close();
  int fd = ::socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
  if (fd < 0) {throw std::runtime_error("Cannot allocate traction socket");}
  auto fail = [&fd](const char * reason) {::close(fd); throw std::runtime_error(reason);};
  const int flags = fcntl(fd, F_GETFL, 0);
  if (flags < 0 || fcntl(fd, F_SETFL, flags | O_NONBLOCK) != 0) {fail("Cannot bound connect");}
  sockaddr_in address{}; address.sin_family = AF_INET;
  address.sin_port = htons(static_cast<std::uint16_t>(impl_->policy.port));
  address.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  if (::connect(fd, reinterpret_cast<sockaddr *>(&address), sizeof(address)) != 0) {
    if (errno != EINPROGRESS) {fail("Traction connect failed");}
    pollfd pending{fd, POLLOUT, 0};
    if (poll(&pending, 1, static_cast<int>(impl_->policy.io_timeout * 1000)) <= 0) {
      fail("Traction connect deadline missed");
    }
    int error = 0; socklen_t size = sizeof(error);
    if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &error, &size) != 0 || error) {fail("Traction connect refused");}
  }
  if (fcntl(fd, F_SETFL, flags) != 0) {fail("Cannot restore socket mode");}
  timeval timeout{}; timeout.tv_sec = static_cast<long>(impl_->policy.io_timeout);
  timeout.tv_usec = static_cast<long>((impl_->policy.io_timeout - timeout.tv_sec) * 1e6);
  if (setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) != 0 ||
    modbus_set_socket(impl_->context, fd) != 0) {fail("Cannot bound send");}
}
Feedback TractionTcp::read()
{
  FeedbackWords words{};
  if (modbus_read_registers(impl_->context, feedback_address, words.size(), words.data()) !=
    static_cast<int>(words.size()))
  {close(); throw std::runtime_error("Traction FC03 deadline/error");}
  return decode_feedback(words);
}
void TractionTcp::write(const Command & command)
{
  const auto words = encode_command(impl_->policy, command);
  // Fixed allowlist: no address, function or raw packet exposed to a caller.
  if (modbus_write_registers(impl_->context, command_address, words.size(), words.data()) !=
    static_cast<int>(words.size()))
  {close(); throw std::runtime_error("Traction FC16 failed; execution unknown");}
}
}  // namespace dgbot_hardware::traction
