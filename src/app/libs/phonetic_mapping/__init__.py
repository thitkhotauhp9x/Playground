import sys

import regex as re
from sympy import And, Not, Or, Symbol, satisfiable
from app.libs.minisat import select
from app.libs.dictionaries.oxford_leaner_dictionary import OxfordLearnerDictionary
from app.libs.dictionaries.regex_dict import RegexDict


def get_phonemes(phonetic: str) -> list[str]:
    pattern = r"""
    (?(DEFINE)
        (?<long_vowel>iː|ɑː|uː|ɔː|ɜː)
        (?<short_vowel>i|ɪ|ʌ|æ|ʊ|u|ɒ|e|ə)
        (?<diphthong>eɪ|əʊ|aɪ|ɔɪ|aʊ|ɪə|eə|ʊə)
        (?<consonant>tʃ|dʒ|p|b|t|d|k|g|f|v|θ|ð|s|z|ʃ|ʒ|h|m|n|ŋ|l|r|j|w)
        (?<vowel>(?&diphthong)|(?&long_vowel)|(?&short_vowel))
        (?<phonetic>(?&vowel)|(?&consonant))
        (?<stress>ˈ)
    )
    (?&vowel)|(?&consonant)
    """
    formatted_pattern = re.sub(r"\s", "", pattern)
    return re.compile(formatted_pattern).findall(phonetic)



PHONEME_MAPPING: dict[str, list[str]] = {
    "a": ["eɪ", "e", "æ", "ʌ", "ɒ", "ɑː", "ɔː", "ɪ", "ə", ""],
    "e": ["iː", "e", "ɪ", "ə", "ɜː", ""],
    "i": ["aɪ", "iː", "ɪ", "ə", "i", ""],
    "o": ["əʊ", "ʌ", "ɒ", "ɑː", "ɔː", "uː", "ʊ", "ɪ", "ə", ""],
    "u": ["uː", "juː", "ʌ", "ʊ", "ɪ", "ə", ""],
    "b": ["b", ""],
    "c": ["s", "k", "ʃ", "tʃ", ""],
    "d": ["d", "dʒ", "t", ""],
    "f": ["f", "v", ""],
    "g": ["g", "dʒ", "ʒ", "f", ""],
    "h": ["h", ""],
    "j": ["dʒ"],
    "k": ["k", ""],
    "l": ["l", ""],
    "m": ["m", ""],
    "n": ["n", ""],
    "p": ["p", "f", ""],
    "qu": ["kw"],
    "r": ["r", ""],
    "s": ["s", "z", "ʒ", "ʃ", ""],
    "t": ["t", "ʃ", "tʃ", ""],
    "v": ["v"],
    "th": ["θ", "ð"],
    "w": ["w", ""],
    "x": ["ks", "gz", "kʃ"],
    "y": ["ɪ", "ə", "j"],
    "z": ["z", "ʒ", ""],
    "-": [""],
}


def tokenize_spelling(spelling: str) -> list[str]:
    """Split a spelling into the longest available mapping keys.

    Mapping keys are sorted longest-first and combined into a regex alternation,
    so a multi-letter key such as ``qu`` is matched before ``q`` or ``u``.
    The final ``.`` is a fallback that preserves any character absent from the
    mapping table, allowing the caller to report it as an unmapped character.

    Example: if the keys include ``qu``, ``q``, and ``u``, then
    ``tokenize_spelling("queen")`` returns ``["qu", "e", "e", "n"]``.
    """
    mapping_keys = sorted(PHONEME_MAPPING, key=len, reverse=True)
    key_pattern = "(?:" + "|".join(re.escape(key) for key in mapping_keys) + ")|."
    return re.findall(key_pattern, spelling.lower())


def map_phonetic(word: str, phonetic: str) -> list[tuple[str, str]] | None:
    """Align letters with phoneme chunks using SymPy's SAT solver.

    The mapping consumes the pronunciation from left to right. Stress marks and
    IPA delimiters are ignored; ``None`` means no valid alignment was found.
    """
    letters = tokenize_spelling(word)
    target = "".join(get_phonemes(phonetic.lower()))
    if not letters:
        return [] if not target else None
    # An edge is a candidate mapping plus the contiguous span it consumes.
    edges: list[list[tuple[Symbol, str, int, int]]] = []
    for i, letter in enumerate(letters):
        choices = PHONEME_MAPPING.get(letter)
        if choices is None:
            raise ValueError(f"No phoneme candidates configured for letter {letter!r}")
        letter_edges = []
        for choice_index, choice in enumerate(choices):
            for start in range(len(target) + 1):
                end = start + len(choice)
                if end <= len(target) and target[start:end] == choice:
                    var = Symbol(f"map_{i}_{choice_index}_{start}")
                    letter_edges.append((var, choice, start, end))
        edges.append(letter_edges)

    if any(not choices for choices in edges):
        return None

    constraints = []
    for choices in edges:
        variables = [edge[0] for edge in choices]
        constraints.append(select(variables, 1))
    for i, choices in enumerate(edges):
        for variable, _, start, end in choices:
            if (i == 0 and start != 0) or (i == len(edges) - 1 and end != len(target)):
                constraints.append(Not(variable))
        if i:
            for previous, _, _, previous_end in edges[i - 1]:
                for current, _, current_start, _ in choices:
                    if previous_end != current_start:
                        constraints.append(Or(Not(previous), Not(current)))

    solution = satisfiable(And(*constraints), algorithm="dpll2")
    if solution is False:
        return None
    result = []
    for letter, choices in zip(letters, edges, strict=True):
        selected = next((edge for edge in choices if solution.get(edge[0], False)), None)
        if selected is None:
            return None
        result.append((letter, selected[1]))
    return result


def render_mapping_result(mapping_result: list[tuple[str, str]]) -> str:
    content = ""
    for letter, phoneme in mapping_result:
        if letter == phoneme:
            content += letter
        elif phoneme == "":
            content += f"<del>{letter}</del>"
        else:
            content += f"<ruby>{letter}<rt>{phoneme}</rt></ruby>"
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
  </head>
  <body>
    <h1>{content}</h1>
  </body>
</html>
"""


def main() -> None:
    for word in RegexDict(regex="al$").find():
        try:
            dictionary = OxfordLearnerDictionary(word)
            phonetic = dictionary.phonetic_br()
            if word and phonetic:
                mapping_result = map_phonetic(
                    word.lower(), phonetic.lower()
                )
                print(mapping_result)
            else:
                print(word, phonetic, file=sys.stderr)
        except Exception as e:
            print(word, e, file=sys.stderr)
            raise e



if __name__ == "__main__":
    main()
