# Project keep rules for R8 (release builds only).
#
# The libraries Readout uses (kotlinx.serialization, Retrofit, OkHttp, Room, Media3, Compose) ship their own
# consumer rules. A rule goes here only for a failure a release build actually showed, with a comment naming
# what broke and why the rule is the narrowest fix.
