"""The letter-to-allophone rules of text2sp0256."""

import io

import pytest
import regex

import text2sp0256
from text2sp0256 import ALLOPHONES, META_RULE_TABLE, RULE_TABLE, Text2sp0256

RULES = [(section, *rule) for section, rules in RULE_TABLE.items() for rule in rules]


@pytest.fixture(name="translator", scope="module")
def fixture_translator():
    """One compiled translator for the module."""
    return Text2sp0256()


def test_allophones_are_the_chips_64_addresses():
    """The SP0256A-AL2 has 64 allophones, addressed 0 through 63."""
    assert sorted(ALLOPHONES.values()) == list(range(64))


def test_rules_emit_known_allophones():
    """Every allophone a rule emits has an address."""
    emitted = {name for *_rule, allophones in RULES for name in allophones}
    assert emitted <= set(ALLOPHONES)


def test_rules_are_filed_under_their_first_character():
    """translate looks rules up by the character at the cursor."""
    assert [match[0] for _section, _left, match, *_rest in RULES] == [
        section for section, *_rule in RULES
    ]


@pytest.mark.parametrize("section", RULE_TABLE)
def test_sections_end_with_an_unconditional_rule(section):
    """A section's last rule takes its own character in any context."""
    assert RULE_TABLE[section][-1][:3] == ("", section, "")


@pytest.mark.parametrize(
    "symbol, matches, rejects",
    [
        ("#", ["A", "EIO", "Y", "AY"], ["", "B"]),
        (".", ["B", "Z"], ["", "S", "X", "GL"]),
        (
            "%",
            ["E", "ER", "ERS", "ES", "ED", "ELY", "ING", "MENT", "OR"],
            ["", "A", "IN", "EL", "MEN", "O", "ESS"],
        ),
        ("&", ["S", "CH", "SH"], ["", "T", "H"]),
        ("@", ["T", "TH", "CH"], ["", "B", "H"]),
        ("^", ["B", "Z"], ["", "A", "Y", "BB"]),
        ("+", ["E", "I", "Y"], ["", "A"]),
        (":", ["", "B", "STR"], ["A", "Y", "BA"]),
        ("*", ["B", "STR"], ["", "A", "Y"]),
        (">", ["O", "U"], ["", "A"]),
        ("<", [" ", "'", "1"], ["", "A"]),
        ("?", ["EA", "IOU", "EY"], ["", "A", "B"]),
    ],
)
def test_meta_symbols(symbol, matches, rejects):
    """Each context symbol accepts exactly its class of letters."""
    pattern = regex.compile(text2sp0256.expand_meta_rule(symbol))
    assert symbol in META_RULE_TABLE
    assert [bool(pattern.fullmatch(text)) for text in matches + rejects] == [
        True
    ] * len(matches) + [False] * len(rejects)


def test_expand_meta_rule_keeps_literal_letters():
    """Letters in a context stand for themselves between the symbols."""
    assert text2sp0256.expand_meta_rule("MAY") == "MAY"
    left = regex.compile(f"(?<=^{text2sp0256.expand_meta_rule('#:.E')})$")
    assert left.search("ASTRBLE")
    assert not left.search("STRBLE")


@pytest.mark.parametrize(
    "left, text, right, subject, fits",
    [
        pytest.param("", "A", ":A", " ASTA ", True, id="[A]:A"),
        pytest.param("", "A", ":T", " ASTA ", False, id="[A]:T"),
        pytest.param("", "A", "*A", " ASTA ", True, id="[A]*A"),
        pytest.param("", "A", "*T", " ASTA ", False, id="[A]*T"),
        pytest.param("", "B", "#<", " BAE ", True, id="[B]#<"),
        pytest.param("", "B", "#E", " BAE ", False, id="[B]#E"),
        pytest.param("", "B", "?<", " BAIE ", True, id="[B]?<"),
        pytest.param("", "B", "?E", " BAIE ", False, id="[B]?E"),
        pytest.param("<:", "A", "", " STA ", True, id="<:[A]"),
        pytest.param("S:", "A", "", " STA ", False, id="S:[A]"),
        pytest.param("<*", "A", "", " STA ", True, id="<*[A]"),
        pytest.param("S*", "A", "", " STA ", False, id="S*[A]"),
        pytest.param("<#", "B", "", " EAB ", True, id="<#[B]"),
        pytest.param("E#", "B", "", " EAB ", False, id="E#[B]"),
        pytest.param("<?", "B", "", " EAIB ", True, id="<?[B]"),
        pytest.param("E?", "B", "", " EAIB ", False, id="E?[B]"),
    ],
)
def test_runs_keep_every_letter_they_take(left, text, right, subject, fits):
    """A run takes its whole class and leaves none for the symbol after it."""
    pattern = text2sp0256.compile_rule(left, text, right)
    assert bool(pattern.match(subject, subject.index(text))) is fits


def test_one_way_symbols_stay_on_their_side():
    """The suffix is read rightwards only, and the digraph classes leftwards only."""
    assert [rule for rule in RULES if "%" in rule[1] or set("&@") & set(rule[3])] == []


def test_suffix_ends_the_right_context():
    """Nothing follows a suffix in a context but the end of the word."""
    assert [rule for rule in RULES if "%" in rule[3][:-1]] == []


@pytest.mark.parametrize(
    "text, allophones",
    [
        ("", []),
        ("-", ["PA1"]),
        (" ", ["PA2"]),
        ("42", ["FF", "OR", "PA3", "TT2", "UW2"]),
        ("CK", ["PA3", "KK2"]),
        ("CKA", ["PA3", "KK1", "AX"]),
        ("TT", ["PA3", "TT2"]),
        ("MB", ["MM"]),
        ("SH", ["SH"]),
        ("PH", ["FF"]),
        ("NG", ["NG"]),
        ("NGA", ["NG", "PA2", "GG1", "AX"]),
        ("TCH", ["PA3", "CH"]),
        ("CE", ["SS", "SS", "IY"]),
        ("CO", ["PA3", "KK3", "OW"]),
        ("QU", ["PA3", "KK3", "WH"]),
        ("FOUR", ["FF", "OR"]),
        ("MAYBE", ["MM", "EY", "BB2", "IY"]),
    ],
)
def test_translate(translator, text, allophones):
    """The first rule whose text and contexts fit wins, and a pause ends the output."""
    assert translator.translate(text) == allophones + ["PA3"]


def test_translate_prefers_the_longest_listed_match(translator):
    """A multi-letter rule consumes all its letters before the next lookup."""
    assert translator.translate("THROUGH ") == ["TH", "RR2", "UW2", "PA2", "PA3"]


def test_left_context_is_read_at_the_cursor(translator):
    """A lone A after a space is the letter's name wherever it is in the text."""
    assert translator.translate("- A ") == ["PA1", "PA2", "EY", "PA2", "PA3"]


@pytest.mark.parametrize(
    "text, allophones",
    [
        pytest.param(
            "IN THE END",
            ["IH", "NN1", "PA2", "DH1", "IY", "PA2", "EH", "NN1", "PA2", "DD1"],
            id="<[THE]<# mid-sentence, [D]< at end of text",
        ),
        pytest.param(
            "THIS IS",
            ["DH1", "IH", "SS", "SS", "PA2", "IH", "ZZ"],
            id="<[THIS]< at start of text, <:#[S]< on the last word",
        ),
        pytest.param(
            "HAPPY",
            ["HH1", "AE", "PA3", "PP", "IY"],
            id="[P]P, #*[Y]< at end of text",
        ),
        pytest.param("MY", ["MM", "AY"], id="<:[Y]< at end of text"),
        pytest.param("A", ["EY"], id="<[A]< alone in the text"),
        pytest.param("OF", ["AX", "VV"], id="[OF]< at end of text"),
        pytest.param("OF.", ["AX", "VV", "PA5", "PA5"], id="[OF]< before punctuation"),
        pytest.param(
            "WIDE",
            ["WW", "AY", "PA2", "DD2"],
            id="[I]^%, #:[E]< at end of text",
        ),
        pytest.param(
            "WIDE.",
            ["WW", "AY", "PA2", "DD2", "PA5", "PA5"],
            id="[I]^%, #:[E]< before punctuation",
        ),
        pytest.param(
            "DOGS", ["PA2", "DD2", "AA", "PA2", "GG2", "ZZ"], id=".[S]< at end of text"
        ),
        pytest.param(
            "CATS", ["PA3", "KK1", "AE", "PA3", "TT1", "SS"], id="[T]S, [S]< at end"
        ),
        pytest.param("ONE", ["WW", "AX", "NN1"], id="<[ONE] at start of text"),
        pytest.param(
            "BOOK", ["PA2", "BB2", "UH", "PA3", "KK2"], id="[OOK]< at end of text"
        ),
        pytest.param("WAS", ["WW", "AX", "ZZ"], id="<[WAS]< as the whole text"),
    ],
)
def test_translate_reads_contexts_around_the_cursor(translator, text, allophones):
    """Contexts are read outwards from the match, with the text's ends as non-letters."""
    assert translator.translate(text) == allophones + ["PA3"]


@pytest.mark.parametrize(
    "text, allophones",
    [
        pytest.param(
            "RIDERS",
            ["RR1", "AY", "PA2", "DD2", "ER1", "ZZ"],
            id="[I]^% before ERS",
        ),
        pytest.param(
            "MAJOR", ["MM", "EY", "PA2", "JH", "ER1"], id="[A]^% before OR, #:[OR]<"
        ),
        pytest.param(
            "PIGMENT",
            ["PA3", "PP", "AY", "PA2", "GG2", "MM", "EH", "NN1", "PA3", "TT2"],
            id="[I]^% before MENT",
        ),
        pytest.param(
            "HOTEL",
            ["HH2", "AA", "PA3", "TT2", "EL"],
            id="[O] not [O]^% before E inside the word",
        ),
        pytest.param(
            "ITEM",
            ["IH", "PA3", "TT2", "EH", "MM"],
            id="[I] not [I]^% before E inside the word",
        ),
        pytest.param("LIZ'S", ["LL", "IH", "ZZ", "ZZ"], id=".['S] after Z"),
        pytest.param(
            "MAX'S", ["MM", "AE", "PA3", "KK2", "SS", "SS"], id="['S] not .['S] after X"
        ),
        pytest.param(
            "FIXED",
            ["FF", "AY", "PA3", "KK2", "SS", "PA3", "TT2"],
            id="#*E[D]< not .E[D]< after X",
        ),
        pytest.param("DAYS", ["PA2", "DD2", "EY", "ZZ"], id="<:#[S]< after Y"),
        pytest.param("BY", ["PA2", "BB2", "AY"], id="[B] not <[B]^ before Y"),
        pytest.param(
            "TYPE", ["PA3", "TT2", "AY", "PA3", "PP"], id="<:[Y]^#, #:[E]< after Y"
        ),
        pytest.param(
            "MONKEYS",
            ["MM", "AX", "NG", "PA3", "KK1", "IY", "ZZ"],
            id="#*?[S]< after EY",
        ),
    ],
)
def test_translate_reads_contexts_as_the_rom_does(translator, text, allophones):
    """Y is a vowel, Z is voiced and X is not, and a suffix ends its word."""
    assert translator.translate(text) == allophones + ["PA3"]


def test_contexts_use_only_the_context_alphabet():
    """A context holds letters, apostrophes and meta symbols, and nothing else."""
    alphabet = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ'") | set(META_RULE_TABLE)
    assert [rule for rule in RULES if not set(rule[1] + rule[3]) <= alphabet] == []


def test_i_before_d_and_a_suffix_is_long(translator):
    """NRL's [I]D% = /AY/ matches at the I of a word like HIDE."""
    index = RULE_TABLE["I"].index(("", "I", "D%", ["AY"]))
    pattern, allophones = translator.rules["I"][index]
    assert allophones == ["AY"]
    assert [
        bool(pattern.match(text, 2)) for text in (" HIDE ", " HIDING ", " HID ")
    ] == [
        True,
        True,
        False,
    ]


@pytest.mark.parametrize(
    "text, allophones",
    [
        ("@", ["PA3"]),
        ("A @ B", ["EY", "PA2", "PA3", "PA2", "PA2", "BB2", "IY"]),
        ("A@B", ["EY", "PA3", "PA2", "BB2", "IY"]),
        ("***", ["PA3", "PA3", "PA3"]),
        ("[\\]^_`{|}~", ["PA3"] * 10),
        ("\u00e9", ["PA3"]),
        ("\u00df", ["PA3"]),
        ("\U0001f600", ["PA3"]),
        ("A\nB", ["EY", "PA3", "PA2", "BB2", "IY"]),
        ("\r", ["PA3"]),
        ("\x00\x7f", ["PA3", "PA3"]),
    ],
)
def test_unlisted_characters_are_pauses(translator, text, allophones):
    """The ROM's last punctuation rule, [] = [PA3], takes any one character."""
    assert translator.translate(text) == allophones + ["PA3"]


def test_unlisted_characters_are_not_letters_to_contexts(translator):
    """[A] between non-letters is the letter's name, as it is between spaces."""
    assert translator.translate("@A@") == ["PA3", "EY", "PA3", "PA3"]


@pytest.mark.parametrize("text", ["hello world", "Maybe 42", "don't", "QUeue"])
def test_translate_reads_letters_in_either_case(translator, text):
    """The ROM folds a-z to A-Z when it selects and compares rules."""
    assert translator.translate(text) == translator.translate(text.upper())


def test_end_of_text_is_the_unlisted_pause(translator):
    """The closing pause is the carriage return ending the text, which has no rule."""
    assert text2sp0256.END_OF_TEXT not in RULE_TABLE
    assert translator.translate("") == text2sp0256.UNLISTED[1]


def test_main_writes_allophone_addresses(monkeypatch):
    """main upper-cases and joins the input lines and writes one byte per allophone."""
    written = io.BytesIO()
    stdout = io.TextIOWrapper(written)
    monkeypatch.setattr(text2sp0256.sys, "stdin", io.StringIO("sh\n42\n"))
    monkeypatch.setattr(text2sp0256.sys, "stdout", stdout)
    text2sp0256.main()
    names = ["SH", "PA2", "FF", "OR", "PA3", "TT2", "UW2", "PA3"]
    assert written.getvalue() == bytes(ALLOPHONES[name] for name in names)
