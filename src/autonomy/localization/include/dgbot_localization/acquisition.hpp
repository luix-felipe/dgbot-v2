#pragma once

#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <string>

namespace dgbot_localization
{
// Pure measurement watchdog. An arrival is not a new acquisition. No clocks,
// ROS publishers, inferred motion or physical approval live in this class.
class Acquisition
{
public:
  Acquisition(double max_age, double max_gap, double future)
  : max_age_(max_age), max_gap_(max_gap), future_(future)
  {
    if (!std::isfinite(max_age) || max_age <= 0 || !std::isfinite(max_gap) || max_gap <= 0 ||
      !std::isfinite(future) || future < 0) {throw std::invalid_argument("Invalid acquisition deadlines");}
  }
  void observe(std::int64_t stamp, std::int64_t now, double wall, bool valid)
  {
    seen_ = true;
    reason_.clear();
    if (stamp <= 0 || now <= 0 || !std::isfinite(wall)) {reason_ = "invalid_stamp_or_clock";}
    else if (stamp <= high_water_) {reason_ = "acquisition_not_advancing";}
    else if ((now-stamp)*1e-9 < -future_) {reason_ = "future_acquisition";}
    else if ((now-stamp)*1e-9 > max_age_) {reason_ = "stale_acquisition";}
    else if (!valid) {reason_ = "invalid_measurement";}
    else if (count_ && wall < arrival_) {reason_ = "steady_clock_regressed";}
    if (!reason_.empty()) {return;}
    high_water_ = stamp; arrival_ = wall; ++count_;
  }
  std::string problem(std::int64_t now, double wall) const
  {
    if (!seen_) {return "waiting_for_measurement";}
    if (!reason_.empty()) {return reason_;}
    if (now <= 0 || !std::isfinite(wall) || wall < arrival_) {return "invalid_clock";}
    const double age = (now-high_water_)*1e-9;
    if (age < -future_) {return "clock_regressed";}
    if (age > max_age_) {return "stale_acquisition";}
    if (wall-arrival_ > max_gap_) {return "arrival_timeout";}
    return {};
  }
  std::int64_t stamp() const {return high_water_;}
  double arrival() const {return arrival_;}
  bool seen() const {return seen_;}
  std::uint64_t count() const {return count_;}
private:
  double max_age_, max_gap_, future_, arrival_{};
  std::int64_t high_water_{};
  std::uint64_t count_{};
  bool seen_{};
  std::string reason_;
};
}  // namespace dgbot_localization
