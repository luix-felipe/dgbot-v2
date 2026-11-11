#include <algorithm>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>

#include "gtest/gtest.h"
#include "dgbot_localization/timing_trace.hpp"

using namespace dgbot_localization::trace;

TEST(TimingHistory, FirstSampleHasUnknownGap)
{
  History h; const auto row = h.observe(100, 1000);
  EXPECT_NE(row.find("\"arrival_gap_ns\":null"), std::string::npos);
  EXPECT_NE(row.find("\"stamp_delta_ns\":null"), std::string::npos);
  EXPECT_EQ(h.count, 1U);
}
TEST(TimingHistory, RepeatedStampDoesNotRenewProgress)
{
  History h; h.observe(100, 1000); const auto row = h.observe(100, 2000);
  EXPECT_EQ(h.repeats, 1U); EXPECT_EQ(h.progress, 1000);
  EXPECT_NE(row.find("\"progress_age_ns\":1000"), std::string::npos);
}
TEST(TimingHistory, CallbackGapAndProgressAreIndependent)
{
  History h; h.observe(100, 1000); const auto row = h.observe(200, 5000);
  EXPECT_EQ(h.progress, 5000);
  EXPECT_NE(row.find("\"arrival_gap_ns\":4000"), std::string::npos);
}
TEST(TimingHistory, RegressionIsRecordedNotAcceptedAsProgress)
{
  History h; h.observe(100, 1000); h.observe(50, 2000);
  EXPECT_EQ(h.regressions, 1U); EXPECT_EQ(h.progress, 1000);
}
TEST(TimingHistory, InvalidStampDoesNotReplaceLastObservedStamp)
{
  History h; h.observe(100, 1000); h.observe(std::nullopt, 2000);
  EXPECT_EQ(h.last_stamp, 100); EXPECT_EQ(h.invalid, 1U);
}
TEST(TimingHistory, ZeroClockIsDistinctFromMissingClock)
{
  EXPECT_EQ(stamp(0, 0), 0); EXPECT_FALSE(stamp(-1, 0));
  EXPECT_FALSE(stamp(1, 1000000000));
  EXPECT_EQ(number(std::nullopt), "null"); EXPECT_EQ(number(0), "0");
}
TEST(TimingJson, EscapesQuotesBackslashesAndControls)
{EXPECT_EQ(quote("a\"\n\\"), "\"a\\\"\\u000a\\\\\"");}
TEST(TimingJson, PreservesUtf8)
{EXPECT_EQ(quote("a\xc3\xa7"), "\"a\xc3\xa7\"");}
TEST(TimingJson, ReplacesTruncatedUtf8)
{EXPECT_EQ(quote("a\xc3"), "\"a\\ufffd\"");}

class TimingFile : public testing::Test
{
protected:
  void SetUp() override
  {
    char directory[] = "/tmp/dgbot_trace_test_XXXXXX";
    const auto made = ::mkdtemp(directory); ASSERT_NE(made, nullptr);
    root = made; path = root/"trace.jsonl";
  }
  void TearDown() override {std::filesystem::remove_all(root);}
  std::string read()
  {std::ifstream stream(path); return {std::istreambuf_iterator<char>(stream), {}};}
  std::filesystem::path root, path;
};
TEST_F(TimingFile, ExistingFileIsNeverOverwritten)
{
  {std::ofstream stream(path); stream << "existing";}
  EXPECT_THROW(Writer(path, 10, 4096), std::runtime_error);
  EXPECT_EQ(read(), "existing");
}
TEST_F(TimingFile, RefusesSymlink)
{
  std::filesystem::create_symlink(root/"elsewhere", path);
  EXPECT_THROW(Writer(path, 10, 4096), std::runtime_error);
  EXPECT_FALSE(std::filesystem::exists(root/"elsewhere"));
}
TEST_F(TimingFile, FooterMarksNormalClosure)
{
  Writer writer(path, 10, 4096); ASSERT_TRUE(writer.append("\"event\":\"sample\""));
  writer.finish("observer_stopped"); writer.finish("ignored");
  EXPECT_NE(read().find("\"truncated\":false"), std::string::npos);
  EXPECT_FALSE(writer.append("\"event\":\"late\""));
}
TEST_F(TimingFile, CapacityIsExplicitAndReservesFooter)
{
  Writer writer(path, 4, 4096);
  for (int i = 0; i < 3; ++i) {ASSERT_TRUE(writer.append("\"event\":\"sample\""));}
  EXPECT_FALSE(writer.append("\"event\":\"overflow\""));
  EXPECT_NE(read().find("\"reason\":\"capacity_limit\""), std::string::npos);
  const auto contents = read();
  EXPECT_EQ(std::count(contents.begin(), contents.end(), '\n'), 4);
}
TEST_F(TimingFile, ByteLimitCannotBeExceededByPayload)
{
  Writer writer(path, 100, 4096);
  EXPECT_FALSE(writer.append("\"text\":"+quote(std::string(5000, 'x'))));
  EXPECT_LT(std::filesystem::file_size(path), 4096U);
  EXPECT_NE(read().find("\"truncated\":true"), std::string::npos);
}
TEST_F(TimingFile, AbruptLossWithoutFooterRemainsIncomplete)
{
  {Writer writer(path, 10, 4096); writer.append("\"event\":\"sample\"");}
  EXPECT_EQ(read().find("\"event\":\"end\""), std::string::npos);
}
