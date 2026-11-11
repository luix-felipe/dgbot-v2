#pragma once

#include <array>
#include <cmath>
#include <cstdint>
#include <map>
#include <string>

#include "dgbot_localization/acquisition.hpp"

namespace dgbot_navigation::offline
{
struct Policy
{
  double max_age{}, max_gap{}, future{}, lease_timeout{}, command_timeout{};
  double max_linear{}, max_angular{};
};
void validate(const Policy &);
inline constexpr std::array<const char *, 8> inputs{{"wheel_odometry", "imu", "ekf", "scan",
  "tf_local", "tf_global", "global_localization", "lifecycle"}};
struct Velocity {double x{}, y{}, yaw{};};
struct Decision
{
  bool ready{}, enabled{};
  std::string fault, reason;
  Velocity output{};
  std::int64_t stamp{};
};

// Deterministic gate core. No networking, ROS services, clocks or actuator API.
class Guard
{
public:
  explicit Guard(const Policy &);
  void evidence(const std::string & name, std::int64_t stamp, bool valid,
    const std::string & owner, std::int64_t now, double wall);
  void lease(std::uint64_t sequence, const std::string & phase, const std::string & goal,
    std::int64_t stamp, const std::string & owner, std::int64_t now, double wall);
  void intent(Velocity, std::int64_t stamp, bool frame_ok, const std::string & owner,
    std::int64_t now, double wall);
  bool enable(bool, std::int64_t now, double wall);
  bool reset(std::int64_t now, double wall);
  void fail(const std::string & reason);
  Decision tick(std::int64_t now, double wall);
  const std::string & phase() const {return phase_;}
private:
  struct Source
  {
    dgbot_localization::Acquisition acquisition;
    std::string owner;
    bool conflict{};
    explicit Source(const Policy & p) : acquisition(p.max_age, p.max_gap, p.future) {}
  };
  bool bind(Source &, const std::string &);
  std::string problem(std::int64_t now, double wall) const;
  Policy policy_;
  std::map<std::string, Source> sources_;
  Source lease_, command_;
  Velocity velocity_;
  std::string phase_{"IDLE"}, goal_, fault_;
  std::uint64_t sequence_{};
  std::int64_t barrier_{};
  double active_since_{};
  bool enabled_{}, command_valid_{};
};
}  // namespace dgbot_navigation::offline
