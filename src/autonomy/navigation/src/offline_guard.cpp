#include "dgbot_navigation/offline_guard.hpp"

#include <algorithm>
#include <cctype>
#include <stdexcept>
#include <utility>

namespace dgbot_navigation::offline
{
void validate(const Policy & p)
{
  for (double value : {p.max_age, p.max_gap, p.future, p.lease_timeout,
    p.command_timeout, p.max_linear, p.max_angular})
  {if (!std::isfinite(value) || value <= 0) {throw std::invalid_argument("Invalid offline guard policy");}}
  if (p.max_age > 5 || p.max_gap > 5 || p.future > 0.1 || p.lease_timeout > 2 ||
    p.command_timeout > 1 || p.max_linear > 1 || p.max_angular > 2)
  {throw std::invalid_argument("Unbounded synthetic policy");}
}
Guard::Guard(const Policy & p) : policy_(p), lease_(p), command_(p)
{
  validate(p);
  for (const auto * name : inputs) {sources_.emplace(name, Source(p));}
}
bool Guard::bind(Source & source, const std::string & owner)
{
  if (owner.empty() || owner.size() > 128) {source.conflict = true;}
  else if (source.owner.empty()) {source.owner = owner;}
  else if (source.owner != owner) {source.conflict = true;}
  if (source.conflict) {fail("publisher_changed_restart_required");}
  return !source.conflict;
}
void Guard::evidence(const std::string & name, std::int64_t stamp, bool valid,
  const std::string & owner, std::int64_t now, double wall)
{
  const auto found = sources_.find(name);
  if (found == sources_.end()) {fail("unknown_evidence_component"); return;}
  auto & source = found->second;
  const bool bound = bind(source, owner);
  source.acquisition.observe(stamp, now, wall, valid && bound);
  if (enabled_ && !source.acquisition.problem(now, wall).empty()) {fail("invalid_evidence:"+name);}
}
void Guard::lease(std::uint64_t sequence, const std::string & phase, const std::string & goal,
  std::int64_t stamp, const std::string & owner, std::int64_t now, double wall)
{
  const bool uuid = goal.size() == 32 && std::all_of(goal.begin(), goal.end(), [](unsigned char c) {
      return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');});
  const bool known = phase == "IDLE" || phase == "WAITING" || phase == "ACTIVE" ||
    phase == "COMPLETE" || phase == "CANCELLED" || phase == "FAULT";
  const bool bound = bind(lease_, owner);
  const bool valid = bound && sequence > sequence_ && known && (phase == "ACTIVE" ? uuid : goal.empty());
  lease_.acquisition.observe(stamp, now, wall, valid);
  if (!lease_.acquisition.problem(now, wall).empty()) {
    if (enabled_) {fail("invalid_mission_lease");}
    return;
  }
  if (phase_ == "ACTIVE" && phase == "ACTIVE" && goal != goal_) {
    fail("goal_changed_without_waiting"); return;
  }
  if (phase != phase_ || goal != goal_) {
    command_valid_ = false; barrier_ = std::max(barrier_, stamp);
    active_since_ = wall;
  }
  phase_ = phase; goal_ = goal; sequence_ = sequence;
  if (phase == "FAULT") {fail("mission_reported_failure");}
  if (phase == "COMPLETE" || phase == "CANCELLED") {enabled_ = false; command_valid_ = false;}
}
void Guard::intent(Velocity velocity, std::int64_t stamp, bool frame_ok, const std::string & owner,
  std::int64_t now, double wall)
{
  const bool bound = bind(command_, owner);
  const bool valid = bound && frame_ok && std::isfinite(velocity.x) && std::isfinite(velocity.y) &&
    std::isfinite(velocity.yaw) && std::hypot(velocity.x, velocity.y) <= policy_.max_linear &&
    std::abs(velocity.yaw) <= policy_.max_angular;
  command_.acquisition.observe(stamp, now, wall, valid);
  command_valid_ = valid && command_.acquisition.problem(now, wall).empty() &&
    enabled_ && phase_ == "ACTIVE" && stamp > barrier_;
  if (enabled_ && phase_ == "ACTIVE" && !command_valid_) {fail("invalid_or_pretransition_intent");}
  if (command_valid_) {velocity_ = velocity;}
}
std::string Guard::problem(std::int64_t now, double wall) const
{
  for (const auto & [name, source] : sources_) {
    if (source.conflict) {return name+":publisher_changed_restart_required";}
    const auto issue = source.acquisition.problem(now, wall);
    if (!issue.empty()) {return name+":"+issue;}
    if (source.acquisition.count() < 2) {return name+":waiting_for_advancement";}
  }
  if (lease_.conflict || command_.conflict) {return "publisher_changed_restart_required";}
  const auto issue = lease_.acquisition.problem(now, wall);
  if (!issue.empty()) {return "lease:"+issue;}
  if (wall-lease_.acquisition.arrival() > policy_.lease_timeout) {return "mission_lease_expired";}
  return {};
}
void Guard::fail(const std::string & reason)
{
  if (fault_.empty()) {fault_ = reason;}
  enabled_ = false; command_valid_ = false;
}
bool Guard::enable(bool enabled, std::int64_t now, double wall)
{
  if (!enabled) {enabled_ = false; command_valid_ = false; return true;}
  if (!fault_.empty() || !problem(now, wall).empty() || phase_ != "IDLE") {return false;}
  barrier_ = now; command_valid_ = false; enabled_ = true; return true;
}
bool Guard::reset(std::int64_t now, double wall)
{
  if (enabled_ || !problem(now, wall).empty() || phase_ != "IDLE") {return false;}
  fault_.clear(); command_valid_ = false; barrier_ = now; return true;
}
Decision Guard::tick(std::int64_t now, double wall)
{
  auto issue = problem(now, wall);
  if (enabled_ && !issue.empty()) {fail(issue);}
  if (enabled_ && phase_ == "ACTIVE") {
    if (command_valid_) {
      issue = command_.acquisition.problem(now, wall);
      if (issue.empty() && (now-command_.acquisition.stamp())*1e-9 > policy_.command_timeout) {
        issue = "intent_expired";
      }
      if (!issue.empty()) {fail(issue);}
    } else if (wall-active_since_ > policy_.command_timeout) {fail("waiting_for_new_intent_timeout");}
  }
  Decision result; result.enabled = enabled_; result.fault = fault_;
  result.ready = enabled_ && fault_.empty() && problem(now, wall).empty();
  result.reason = !fault_.empty() ? fault_ : (!issue.empty() ? issue : (enabled_ ? phase_ : "disarmed"));
  if (result.ready && phase_ == "ACTIVE" && command_valid_) {
    result.output = velocity_; result.stamp = command_.acquisition.stamp();
  }
  return result;
}
}  // namespace dgbot_navigation::offline
