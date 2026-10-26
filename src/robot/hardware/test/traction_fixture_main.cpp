#include "traction_fixture.hpp"
#include <csignal>
#include <iostream>

namespace
{
volatile std::sig_atomic_t stopped = 0, frozen = 0;
void stop(int) {stopped = 1;}
void freeze(int) {frozen = 1;}
}
int main()
{
  std::signal(SIGINT, stop); std::signal(SIGTERM, stop); std::signal(SIGUSR1, freeze);
  traction_test::Fixture fixture;
  std::cout << "SYNTHETIC_FIXTURE_PORT=" << fixture.settings().port << std::endl;
  while (!stopped) {
    if (frozen) {fixture.fault(traction_test::Fault::frozen);}
    std::this_thread::sleep_for(std::chrono::milliseconds(5));
  }
  return 0;
}
