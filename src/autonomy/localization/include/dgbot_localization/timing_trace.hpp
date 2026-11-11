#pragma once

#include <cerrno>
#include <cstdint>
#include <cstring>
#include <fcntl.h>
#include <optional>
#include <stdexcept>
#include <string>
#include <sys/stat.h>
#include <unistd.h>

namespace dgbot_localization::trace
{
inline std::string quote(const std::string & text)
{
  constexpr char hex[] = "0123456789abcdef";
  std::string result = "\"";
  for (std::size_t i = 0; i < text.size(); ++i) {
    const auto c = static_cast<unsigned char>(text[i]);
    if (c == '"' || c == '\\') {result += '\\'; result += c;}
    else if (c < 32) {result += "\\u00"; result += hex[c >> 4]; result += hex[c & 15];}
    else if (c < 128) {result += c;}
    else {
      // Keep valid UTF-8, replace malformed/truncated diagnostic text. A byte
      // cap must not produce invalid JSON if it cuts a multibyte character.
      const std::size_t length = c >= 0xc2 && c <= 0xdf ? 2 :
        (c >= 0xe0 && c <= 0xef ? 3 : (c >= 0xf0 && c <= 0xf4 ? 4 : 0));
      bool valid = length && i+length <= text.size();
      for (std::size_t j = 1; valid && j < length; ++j) {
        const auto next = static_cast<unsigned char>(text[i+j]);
        valid = next >= 0x80 && next <= 0xbf;
      }
      if (valid) {
        const auto next = static_cast<unsigned char>(text[i+1]);
        valid = !(c == 0xe0 && next < 0xa0) && !(c == 0xed && next >= 0xa0) &&
          !(c == 0xf0 && next < 0x90) && !(c == 0xf4 && next > 0x8f);
      }
      if (valid) {result.append(text, i, length); i += length-1;}
      else {result += "\\ufffd";}
    }
  }
  return result + '"';
}
inline std::string number(std::optional<std::int64_t> value)
{return value ? std::to_string(*value) : "null";}
inline std::optional<std::int64_t> stamp(std::int32_t sec, std::uint32_t nsec)
{
  if (sec < 0 || nsec >= 1000000000U) {return std::nullopt;}
  return static_cast<std::int64_t>(sec)*1000000000LL+nsec;
}

// Observed progression, NOT measurement acceptance or a replacement watchdog.
struct History
{
  std::optional<std::int64_t> arrival, last_stamp, progress;
  std::uint64_t count{}, repeats{}, regressions{}, invalid{};
  std::string observe(std::optional<std::int64_t> value, std::int64_t wall)
  {
    const auto gap = arrival ? std::optional<std::int64_t>(wall-*arrival) : std::nullopt;
    const auto delta = value && last_stamp ? std::optional<std::int64_t>(*value-*last_stamp) : std::nullopt;
    ++count; arrival = wall;
    if (!value) {++invalid;}
    else {
      if (!last_stamp || *value > *last_stamp) {progress = wall;}
      if (delta && *delta == 0) {++repeats;}
      if (delta && *delta < 0) {++regressions;}
      last_stamp = value;
    }
    return ",\"count\":"+std::to_string(count)+",\"arrival_gap_ns\":"+number(gap)+
           ",\"stamp_delta_ns\":"+number(delta)+",\"progress_age_ns\":"+
           number(progress ? std::optional<std::int64_t>(wall-*progress) : std::nullopt)+
           ",\"repeats\":"+std::to_string(repeats)+",\"regressions\":"+
           std::to_string(regressions)+",\"invalid\":"+std::to_string(invalid);
  }
};

// Exclusive, bounded, regular JSONL file. No truncation of an existing capture.
// Reserve one record and 512 bytes for a footer; missing footer means incomplete.
class Writer
{
public:
  Writer(const std::string & path, std::uint64_t records, std::uint64_t bytes)
  : max_records_(records), max_bytes_(bytes)
  {
    if (path.empty() || records < 4 || records > 2000000 || bytes < 4096 || bytes > 268435456) {
      throw std::invalid_argument("Explicit output file and bounded trace limits required");
    }
    fd_ = ::open(path.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (fd_ < 0) {throw std::runtime_error("Cannot create exclusive timing trace: "+std::string(std::strerror(errno)));}
  }
  ~Writer() {if (fd_ >= 0) {::close(fd_);}}
  Writer(const Writer &) = delete;
  Writer & operator=(const Writer &) = delete;
  bool append(const std::string & fields)
  {
    if (closed_) {return false;}
    const std::string line = "{\"sequence\":"+std::to_string(records_+1)+","+fields+"}\n";
    if (records_+1 >= max_records_ || bytes_+line.size()+512 > max_bytes_) {
      finish("capacity_limit", true); return false;
    }
    write(line); ++records_; return true;
  }
  void finish(const std::string & reason, bool truncated = false)
  {
    if (closed_) {return;}
    const auto line = "{\"event\":\"end\",\"reason\":"+quote(reason)+
      ",\"truncated\":"+(truncated ? "true" : "false")+
      ",\"records_before_footer\":"+std::to_string(records_)+"}\n";
    if (line.size() > 512 || bytes_+line.size() > max_bytes_) {throw std::runtime_error("Trace footer budget exhausted");}
    write(line); closed_ = true;
  }
  bool closed() const {return closed_;}
private:
  void write(const std::string & line)
  {
    std::size_t offset = 0;
    while (offset < line.size()) {
      const auto count = ::write(fd_, line.data()+offset, line.size()-offset);
      if (count < 0 && errno == EINTR) {continue;}
      if (count <= 0) {throw std::runtime_error("Timing trace write failed");}
      offset += static_cast<std::size_t>(count);
    }
    bytes_ += line.size();
  }
  int fd_{-1};
  std::uint64_t max_records_, max_bytes_, records_{}, bytes_{};
  bool closed_{};
};
}  // namespace dgbot_localization::trace
