#include "dgbot_hardware/industrial.hpp"

#include <arpa/inet.h>
#include <cerrno>
#include <cmath>
#include <cstring>
#include <fcntl.h>
#include <modbus/modbus.h>
#include <poll.h>
#include <stdexcept>
#include <sys/socket.h>
#include <unistd.h>

namespace dgbot_hardware::industrial
{
struct ReadOnlyTcp::Impl
{
  TcpSettings settings;
  modbus_t * context{nullptr};
};

ReadOnlyTcp::ReadOnlyTcp(const TcpSettings & settings) : impl_(std::make_unique<Impl>())
{
  in_addr address{};
  if (inet_pton(AF_INET, settings.host.c_str(), &address) != 1 || settings.port < 1 ||
    settings.port > 65535 || settings.unit_id < 0 || settings.unit_id > 255 ||
    !std::isfinite(settings.timeout) || settings.timeout < 0.01 || settings.timeout > 2.0)
  {throw std::runtime_error("Invalid TCP settings");}
  impl_->settings = settings;
  impl_->context = modbus_new_tcp(settings.host.c_str(), settings.port);
  if (!impl_->context) {throw std::runtime_error("Cannot allocate Modbus context");}
  const auto timeout_us = static_cast<std::uint32_t>(settings.timeout * 1e6);
  if (modbus_set_slave(impl_->context, settings.unit_id) != 0 ||
    modbus_set_response_timeout(impl_->context, timeout_us / 1000000, timeout_us % 1000000) != 0 ||
    modbus_set_byte_timeout(impl_->context, 0, 0) != 0)
  {modbus_free(impl_->context); throw std::runtime_error("Cannot configure bounded Modbus timeout");}
  // No automatic library recovery: reconnects are explicit and never resend writes.
}
ReadOnlyTcp::~ReadOnlyTcp() {close(); modbus_free(impl_->context);}
void ReadOnlyTcp::close()
{
  if (modbus_get_socket(impl_->context) >= 0) {
    modbus_close(impl_->context); modbus_set_socket(impl_->context, -1);
  }
}
void ReadOnlyTcp::connect()
{
  close();
  int socket = ::socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
  if (socket < 0) {throw std::runtime_error("Cannot allocate TCP socket");}
  auto fail = [&socket](const std::string & reason) {
    ::close(socket); throw std::runtime_error(reason);
  };
  const int flags = fcntl(socket, F_GETFL, 0);
  if (flags < 0 || fcntl(socket, F_SETFL, flags | O_NONBLOCK) != 0) {fail("Cannot bound TCP connect");}
  sockaddr_in address{}; address.sin_family = AF_INET;
  address.sin_port = htons(static_cast<std::uint16_t>(impl_->settings.port));
  if (inet_pton(AF_INET, impl_->settings.host.c_str(), &address.sin_addr) != 1) {fail("Numeric IPv4 required");}
  if (::connect(socket, reinterpret_cast<sockaddr *>(&address), sizeof(address)) != 0) {
    if (errno != EINPROGRESS) {fail(std::string("TCP connect: ") + std::strerror(errno));}
    pollfd pending{socket, POLLOUT, 0};
    if (poll(&pending, 1, static_cast<int>(impl_->settings.timeout * 1000)) <= 0) {fail("TCP connect timeout/interruption");}
    int error = 0; socklen_t size = sizeof(error);
    if (getsockopt(socket, SOL_SOCKET, SO_ERROR, &error, &size) != 0 || error != 0) {fail("TCP connect refused/failed");}
  }
  if (fcntl(socket, F_SETFL, flags) != 0) {fail("Cannot restore TCP socket mode");}
  // Also bound send(), not just libmodbus's receive/select deadline.
  timeval timeout{};
  timeout.tv_sec = static_cast<long>(impl_->settings.timeout);
  timeout.tv_usec = static_cast<long>((impl_->settings.timeout - timeout.tv_sec) * 1e6);
  if (setsockopt(socket, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) != 0 ||
    modbus_set_socket(impl_->context, socket) != 0) {fail("Cannot configure TCP socket");}
}
std::vector<std::uint16_t> ReadOnlyTcp::read(const Block & block)
{
  if ((block.function != 3 && block.function != 4) || block.address < 0 ||
    block.words < 1 || block.words > 125 || block.address > 65536 - block.words)
  {throw std::runtime_error("Unapproved read block");}
  if (modbus_get_socket(impl_->context) < 0) {throw std::runtime_error("TCP is not connected");}
  std::vector<std::uint16_t> values(block.words);
  const int received = block.function == 3 ?
    modbus_read_registers(impl_->context, block.address, block.words, values.data()) :
    modbus_read_input_registers(impl_->context, block.address, block.words, values.data());
  if (received != block.words) {
    const std::string error = "Modbus FC" + std::to_string(block.function) + " address=" +
      std::to_string(block.address) + " words=" + std::to_string(block.words) + ": " + modbus_strerror(errno);
    close(); throw std::runtime_error(error);
  }
  return values;
}
}  // namespace dgbot_hardware::industrial
