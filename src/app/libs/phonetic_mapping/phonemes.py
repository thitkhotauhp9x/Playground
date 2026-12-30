"""Normalize and tokenize the supported British-English IPA subset."""

import regex as re

_IPA_PATTERN = re.compile(
    r"""
    (?(DEFINE)
        (?<long_vowel>iː|ɑː|uː|ɔː|ɜː)
        (?<short_vowel>i|ɪ|ʌ|æ|ʊ|u|ɒ|e|ə)
        (?<diphthong>eɪ|əʊ|aɪ|ɔɪ|aʊ|ɪə|eə|ʊə)
        (?<consonant>tʃ|dʒ|p|b|t|d|k|g|f|v|θ|ð|s|z|ʃ|ʒ|h|m|n|ŋ|l|r|j|w)
        (?<vowel>(?&diphthong)|(?&long_vowel)|(?&short_vowel))
    )
    (?&vowel)|(?&consonant)
    """,
    flags=re.VERBOSE,
)


def normalize_ipa(phonetic: str) -> str:
    """Normalize Oxford-style IPA notation for non-rhotic BrE alignment.

    Parenthesized IPA segments denote optional pronunciation material in
    Oxford entries (for example, the optional /r/ in /ə(r)/). Omit the entire
    optional segment rather than making its contents mandatory.
    """
    normalized = phonetic.lower().replace("ɡ", "g")
    normalized = re.sub(r"\([^()]*\)", "", normalized)
    for marker in ("/", "[", "]", "ˈ", "ˌ", " "):
        normalized = normalized.replace(marker, "")
    return normalized


def tokenize_ipa(phonetic: str) -> list[str]:
    """Extract supported phoneme tokens after normalizing IPA input."""
    return _IPA_PATTERN.findall(normalize_ipa(phonetic))


def get_phonemes(phonetic: str) -> list[str]:
    """Extract supported phonemes using the original raw, case-sensitive input."""
    return _IPA_PATTERN.findall(phonetic)
