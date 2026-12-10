#pragma once

// Reuse the original collector for manual profiles and their checkpoint format.
#pragma push_macro("CAFA_CORE_II")
#pragma push_macro("CAFA_CORE_III")
#pragma push_macro("CAFA_CORE_III_NEXT")
#pragma push_macro("CAFA_CORE_III_FAST")
#pragma push_macro("CAFA_CORE_III_PERIODIC")
#pragma push_macro("CAFA_CORE_III_MATH")
#pragma push_macro("CAFA_CORE_III_LP")
#undef CAFA_CORE_II
#undef CAFA_CORE_III
#undef CAFA_CORE_III_NEXT
#undef CAFA_CORE_III_FAST
#undef CAFA_CORE_III_PERIODIC
#undef CAFA_CORE_III_MATH
#undef CAFA_CORE_III_LP
#define siqs_resumable siqs_resumable_legacy
#include "siqs_resume.hpp"
#undef siqs_resumable
#pragma pop_macro("CAFA_CORE_III_LP")
#pragma pop_macro("CAFA_CORE_III_MATH")
#pragma pop_macro("CAFA_CORE_III_PERIODIC")
#pragma pop_macro("CAFA_CORE_III_FAST")
#pragma pop_macro("CAFA_CORE_III_NEXT")
#pragma pop_macro("CAFA_CORE_III")
#pragma pop_macro("CAFA_CORE_II")
