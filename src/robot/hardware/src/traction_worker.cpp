#include "dgbot_hardware/traction.hpp"

#include <atomic>
#include <condition_variable>
#include <mutex>
#include <random>
#include <thread>

namespace dgbot_hardware::traction
{
struct Worker::Impl
{
  explicit Impl(const Policy & p) : policy(p) {validate(p);}
  Policy policy;
  std::atomic<bool> quit{false}, inhibit{false};
  std::thread thread;
  mutable std::mutex mutex;
  std::condition_variable event;
  Snapshot snapshot;
  std::string reason{"not started"};
  Wheels command{};
  Time produced{};
  std::uint64_t generation{}, request{}, completed{};
  bool enable{}, success{}, finished{}, started{};

  void publish(const Session & session)
  {
    std::lock_guard<std::mutex> lock(mutex);
    snapshot = {session.position(), session.velocity(), session.acquired(), session.state(),
      session.id(), session.ack(), session.valid()};
    reason = session.reason(); event.notify_all();
  }
  void run()
  {
    auto id = std::random_device{}(); if (!id) {id = 1;}
    Session session(policy, id);
    TractionTcp tcp(policy);
    std::uint64_t seen_generation{}, seen_request{};
    bool desired_enable{};
    try {
      tcp.connect();
      auto next = Clock::now();
      while (!quit) {
        session.observe(tcp.read(), Clock::now());
        Wheels latest{}; Time generated{}; std::uint64_t gen{}, req{};
        {
          std::lock_guard<std::mutex> lock(mutex);
          latest = command; generated = produced; gen = generation;
          req = request; desired_enable = enable;
        }
        if (inhibit) {session.fail("External inhibit / lifecycle or service deadline");}
        if (gen != seen_generation) {
          session.offer(latest, gen, generated, Clock::now()); seen_generation = gen;
        }
        if (req != seen_request) {
          const bool accepted = session.request_enable(desired_enable, Clock::now());
          seen_request = req;
          if (!accepted) {
            std::lock_guard<std::mutex> lock(mutex);
            completed = req; success = false; event.notify_all();
          }
        }
        if (const auto command = session.take_command(Clock::now())) {tcp.write(*command);}
        session.tick(Clock::now());
        publish(session);
        {
          std::lock_guard<std::mutex> lock(mutex);
          if (seen_request && completed != seen_request &&
            (session.state() == State::fault ||
            (desired_enable ? session.state() == State::armed : session.state() == State::ready)))
          {
            completed = seen_request; success = session.state() != State::fault; event.notify_all();
          }
        }
        if (session.state() == State::fault) {break;}
        next += std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(policy.cycle));
        // Never replay backlog cycles after network delay.
        if (next < Clock::now()) {next = Clock::now();}
        std::unique_lock<std::mutex> lock(mutex);
        event.wait_until(lock, next, [this] {return quit.load() || inhibit.load();});
      }
    } catch (const std::exception & error) {
      session.fail(error.what());
    }
    if (inhibit) {session.fail("External inhibit / lifecycle or service deadline");}
    // No reconnect and no retry of nonzero commands, even after lost FC16/ACK.
    // Best effort only: failure of this send does not prevent local fixture lease expiry.
    if (session.state() != State::ready && session.state() != State::observing) {
      try {tcp.write(session.emergency_inhibit());} catch (const std::exception &) {}
    }
    tcp.close();
    if (session.state() != State::fault) {session.fail("Worker stopped; physical stop not inferred");}
    publish(session);
    std::lock_guard<std::mutex> lock(mutex);
    finished = true; success = false; completed = request; event.notify_all();
  }
};
Worker::Worker(const Policy & p) : impl_(std::make_unique<Impl>(p)) {}
Worker::~Worker() {stop();}
bool Worker::start()
{
  {
    std::lock_guard<std::mutex> lock(impl_->mutex);
    if (impl_->started) {return false;}
    impl_->started = true;
  }
  impl_->thread = std::thread([this] {
      try {impl_->run();} catch (const std::exception & error) {
        // Construction/random source failures must also wake configure/service
        // callers. The transport unwinds; no reconnect or nonzero replay.
        std::lock_guard<std::mutex> lock(impl_->mutex);
        impl_->snapshot.state = State::fault; impl_->snapshot.valid = false;
        impl_->reason = error.what(); impl_->finished = true;
        impl_->success = false; impl_->completed = impl_->request; impl_->event.notify_all();
      }
    });
  std::unique_lock<std::mutex> lock(impl_->mutex);
  const bool ready = impl_->event.wait_for(lock,
    std::chrono::duration<double>(2 * impl_->policy.feedback_timeout + 2 * impl_->policy.io_timeout),
    [this] {return impl_->snapshot.state == State::ready || impl_->finished;});
  const bool success = ready && impl_->snapshot.state == State::ready;
  lock.unlock();
  if (!success) {inhibit(); stop();}
  return success;
}
void Worker::stop()
{
  impl_->quit = true; impl_->event.notify_all();
  if (impl_->thread.joinable()) {impl_->thread.join();}
}
bool Worker::offer(const Wheels & wheels, Time now)
{
  std::unique_lock<std::mutex> lock(impl_->mutex, std::try_to_lock);
  if (!lock.owns_lock() || impl_->finished) {return false;}
  impl_->command = wheels; impl_->produced = now; ++impl_->generation; return true;
}
bool Worker::snapshot(Snapshot & out) const
{
  std::unique_lock<std::mutex> lock(impl_->mutex, std::try_to_lock);
  if (!lock.owns_lock()) {return false;}
  out = impl_->snapshot; return true;
}
bool Worker::set_enabled(bool enabled)
{
  std::unique_lock<std::mutex> lock(impl_->mutex);
  // Serialize transactions; a second ROS caller cannot replace a pending arm.
  if (impl_->finished || impl_->quit || impl_->request != impl_->completed) {return false;}
  const auto request = ++impl_->request; impl_->enable = enabled;
  impl_->event.notify_all();
  const bool done = impl_->event.wait_for(lock,
    std::chrono::duration<double>(impl_->policy.ack_timeout + 4 * impl_->policy.io_timeout +
    4 * impl_->policy.cycle), [this, request] {return impl_->completed == request || impl_->finished;});
  if (!done) {impl_->inhibit = true; impl_->event.notify_all();}
  return done && !impl_->finished && impl_->success;
}
void Worker::inhibit() {impl_->inhibit = true; impl_->event.notify_all();}
std::string Worker::reason() const
{std::lock_guard<std::mutex> lock(impl_->mutex); return impl_->reason;}
}  // namespace dgbot_hardware::traction
