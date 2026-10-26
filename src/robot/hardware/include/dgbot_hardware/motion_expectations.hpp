#ifndef DGBOT_HARDWARE__MOTION_EXPECTATIONS_HPP_
#define DGBOT_HARDWARE__MOTION_EXPECTATIONS_HPP_

#include <array>
#include <cmath>
#include <stdexcept>

namespace dgbot_hardware
{

// Validation oracle only: exact SE(2) displacement for a constant body twist.
// This does not command joints or replace the upstream Mecanum controller.
inline std::array<double, 3> expected_planar_motion(
  double vx, double vy, double wz, double duration)
{
  if (!std::isfinite(vx) || !std::isfinite(vy) || !std::isfinite(wz) ||
    !std::isfinite(duration) || duration < 0.0)
  {
    throw std::invalid_argument("Motion oracle requires finite input and nonnegative time");
  }
  const double angle = wz * duration;
  const double sinc = std::abs(angle) < 1e-6 ?
    1.0 - angle * angle / 6.0 : std::sin(angle) / angle;
  const double cosc = std::abs(angle) < 1e-6 ?
    angle / 2.0 - angle * angle * angle / 24.0 : (1.0 - std::cos(angle)) / angle;
  return {duration * (sinc * vx - cosc * vy),
    duration * (cosc * vx + sinc * vy), angle};
}

inline std::array<int, 4> expected_mecanum_signs(double vx, double vy, double wz, double projection)
{
  const std::array<double, 4> numerators = {
    vx - vy - projection * wz, vx + vy + projection * wz,
    vx + vy - projection * wz, vx - vy + projection * wz};
  std::array<int, 4> signs{};
  for (std::size_t i = 0; i < signs.size(); ++i) {
    signs[i] = std::abs(numerators[i]) < 1e-8 ? 0 : (numerators[i] > 0.0 ? 1 : -1);
  }
  return signs;
}

}  // namespace dgbot_hardware
#endif  // DGBOT_HARDWARE__MOTION_EXPECTATIONS_HPP_
