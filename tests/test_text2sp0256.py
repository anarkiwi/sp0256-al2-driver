"""The letter-to-allophone rules of text2sp0256."""

import io
import re

import pytest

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
        ("#", ["A", "EIO"], ["", "B"]),
        (".", ["B", "GL"], ["", "S"]),
        ("%", ["E", "ER", "ING", "ELY"], ["", "A", "IN"]),
        ("&", ["S", "CH", "SH"], ["", "T", "H"]),
        ("@", ["T", "TH", "CH"], ["", "B", "H"]),
        ("^", ["B", "Z"], ["", "A", "BB"]),
        ("+", ["E", "I", "Y"], ["", "A"]),
        (":", ["", "B", "STR"], ["A", "BA"]),
        ("*", ["B", "STR"], ["", "A"]),
        (">", ["O", "U"], ["", "A"]),
        ("<", [" ", "'", "1"], ["", "A"]),
        ("?", ["EA", "IOU"], ["", "A", "B"]),
    ],
)
def test_meta_symbols(symbol, matches, rejects):
    """Each context symbol accepts exactly its class of letters."""
    pattern = re.compile(text2sp0256.expand_meta_rule(symbol))
    assert symbol in META_RULE_TABLE
    assert [bool(pattern.fullmatch(text)) for text in matches + rejects] == [
        True
    ] * len(matches) + [False] * len(rejects)


def test_expand_meta_rule_keeps_literal_letters():
    """Letters in a context stand for themselves between the symbols."""
    assert text2sp0256.expand_meta_rule("MAY") == "MAY"
    assert re.fullmatch(text2sp0256.expand_meta_rule("#:.E"), "ASTRBLE")
    assert not re.fullmatch(text2sp0256.expand_meta_rule("#:.E"), "STRBLE")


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


def test_translate_reports_text_no_rule_matches(translator, monkeypatch):
    """A section without a rule for the text at the cursor is an error."""
    monkeypatch.setitem(translator.rules, "Q", [])
    with pytest.raises(ValueError, match="QU"):
        translator.translate("A QU")


def test_translate_rejects_characters_without_rules(translator):
    """Lower case and unlisted punctuation have no section."""
    with pytest.raises(KeyError):
        translator.translate("a")


def test_main_writes_allophone_addresses(monkeypatch):
    """main upper-cases and joins the input lines and writes one byte per allophone."""
    written = io.BytesIO()
    stdout = io.TextIOWrapper(written)
    monkeypatch.setattr(text2sp0256.sys, "stdin", io.StringIO("sh\n42\n"))
    monkeypatch.setattr(text2sp0256.sys, "stdout", stdout)
    text2sp0256.main()
    names = ["SH", "PA2", "FF", "OR", "PA3", "TT2", "UW2", "PA3"]
    assert written.getvalue() == bytes(ALLOPHONES[name] for name in names)
