# -*- code: utf8 -*-
import enum
import re
import unittest
from collections import namedtuple
from datetime import date

import pytest

from parsy import (
    ParseError,
    alt,
    any_char,
    char_from,
    decimal_digit,
    digit,
    forward_declaration,
    from_enum,
    generate,
    index,
    letter,
    line_info,
    line_info_at,
    match_item,
    peek,
    regex,
    seq,
    string,
    string_from,
    whitespace,
)
from parsy import (
    test_char as parsy_test_char,  # to stop pytest thinking this function is a test
)
from parsy import (
    test_item as parsy_test_item,  # to stop pytest thinking this function is a test
)


def test_string():
    parser = string("x")
    assert parser.parse("x") == "x"

    with pytest.raises(ParseError):
        parser.parse("y")


def test_string_transform():
    parser = string("x", transform=lambda s: s.lower())
    assert parser.parse("x") == "x"
    assert parser.parse("X") == "x"

    with pytest.raises(ParseError):
        parser.parse("y")


def test_string_transform_2():
    parser = string("Cat", transform=lambda s: s.lower())
    assert parser.parse("cat") == "Cat"
    assert parser.parse("CAT") == "Cat"
    assert parser.parse("CaT") == "Cat"

    with pytest.raises(ParseError):
        parser.parse("dog")


def test_regex_str():
    parser = regex(r"[0-9]")

    assert parser.parse("1") == "1"
    assert parser.parse("4") == "4"

    with pytest.raises(ParseError):
        parser.parse("x")


def test_regex_bytes():
    parser = regex(rb"[0-9]")

    assert parser.parse(b"1") == b"1"
    assert parser.parse(b"4") == b"4"

    with pytest.raises(ParseError):
        parser.parse(b"x")


def test_regex_compiled():
    parser = regex(re.compile(r"[0-9]"))
    assert parser.parse("1") == "1"
    with pytest.raises(ParseError):
        parser.parse("x")


def test_regex_group_number():
    parser = regex(re.compile(r"a([0-9])b"), group=1)
    assert parser.parse("a1b") == "1"
    with pytest.raises(ParseError):
        parser.parse("x")


def test_regex_group_name():
    parser = regex(re.compile(r"a(?P<name>[0-9])b"), group="name")
    assert parser.parse("a1b") == "1"
    with pytest.raises(ParseError):
        parser.parse("x")


def test_regex_group_tuple():
    parser = regex(re.compile(r"a([0-9])b([0-9])c"), group=(1, 2))
    assert parser.parse("a1b2c") == ("1", "2")
    with pytest.raises(ParseError):
        parser.parse("x")


def test_then():
    xy_parser = string("x") >> string("y")
    assert xy_parser.parse("xy") == "y"

    with pytest.raises(ParseError):
        xy_parser.parse("y")
    with pytest.raises(ParseError):
        xy_parser.parse("z")


def test_bind():
    piped = None

    def binder(x):
        nonlocal piped
        piped = x
        return string("y")

    parser = string("x").bind(binder)

    assert parser.parse("xy") == "y"
    assert piped == "x"

    with pytest.raises(ParseError):
        parser.parse("x")


def test_map():
    parser = digit.map(int)
    assert parser.parse("7") == 7


def test_combine():
    parser = seq(digit, letter).combine(lambda d, l: (d, l))
    assert parser.parse("1A") == ("1", "A")


def test_combine_dict():
    ddmmyyyy = (
        seq(
            regex(r"[0-9]{2}").map(int).tag("day"),
            regex(r"[0-9]{2}").map(int).tag("month"),
            regex(r"[0-9]{4}").map(int).tag("year"),
        )
        .map(dict)
        .combine_dict(date)
    )
    assert ddmmyyyy.parse("05042003") == date(2003, 4, 5)


def test_combine_dict_list():
    Pair = namedtuple("Pair", ["word", "number"])
    parser = seq(
        regex(r"[A-Z]+").tag("word"),
        regex(r"[0-9]+").map(int).tag("number"),
    ).combine_dict(Pair)
    assert parser.parse("ABC123") == Pair(word="ABC", number=123)


def test_combine_dict_skip_none():
    Pair = namedtuple("Pair", ["word", "number"])
    parser = seq(
        regex(r"[A-Z]+").tag("word"),
        whitespace.tag(None),
        regex(r"[0-9]+").map(int).tag("number"),
    ).combine_dict(Pair)
    assert parser.parse("ABC   123") == Pair(word="ABC", number=123)


def test_combine_dict_skip_underscores():
    Pair = namedtuple("Pair", ["word", "number"])
    parser = seq(
        regex(r"[A-Z]+").tag("word"),
        whitespace.tag("_whitespace"),
        regex(r"[0-9]+").map(int).tag("number"),
    ).combine_dict(Pair)
    assert parser.parse("ABC   123") == Pair(word="ABC", number=123)


def test_concat():
    parser = letter.many().concat()
    assert parser.parse("") == ""
    assert parser.parse("abc") == "abc"


def test_concat_from_byte_stream():
    any_byte = parsy_test_item(lambda _: True, "any byte")
    parser = any_byte.map(lambda b: b.decode("ascii")).many().concat()
    assert parser.parse(b"") == ""
    assert parser.parse(b"abc") == "abc"


def test_generate():
    x = y = None

    @generate
    def xy():
        nonlocal x
        nonlocal y
        x = yield string("x")
        y = yield string("y")
        return 3

    assert xy.parse("xy") == 3
    assert x == "x"
    assert y == "y"


def test_generate_return_parser():
    @generate
    def example():
        yield string("x")
        return string("y")

    assert example.parse("xy") == "y"


def test_mark():
    parser = (letter.many().mark() << string("\n")).many()

    lines = parser.parse("asdf\nqwer\n")

    assert len(lines) == 2

    (start, letters, end) = lines[0]
    assert start == (0, 0)
    assert letters == ["a", "s", "d", "f"]
    assert end == (0, 4)

    (start, letters, end) = lines[1]
    assert start == (1, 0)
    assert letters == ["q", "w", "e", "r"]
    assert end == (1, 4)


def test_tag():
    parser = letter.many().concat().tag("word")
    assert parser.sep_by(string(",")).parse("this,is,a,list") == [
        ("word", "this"),
        ("word", "is"),
        ("word", "a"),
        ("word", "list"),
    ]


def test_tag_map_dict():
    parser = seq(letter.tag("first_letter"), letter.many().concat().tag("remainder")).map(dict)
    assert parser.parse("Hello") == {"first_letter": "H", "remainder": "ello"}


def test_generate_desc():
    @generate("a thing")
    def thing():
        yield string("t")

    with pytest.raises(ParseError) as err:
        thing.parse("x")

    ex = err.value

    assert ex.expected == frozenset(["a thing"])
    assert ex.stream == "x"
    assert ex.index == 0


def test_generate_default_desc():
    # We shouldn't give a default desc, the messages from the internal
    # parsers should bubble up.
    @generate
    def thing():
        yield string("a")
        yield string("b")

    with pytest.raises(ParseError) as err:
        thing.parse("ax")

    ex = err.value

    assert ex.expected == frozenset(["b"])
    assert ex.stream == "ax"
    assert ex.index == 1

    assert "expected 'b' at 0:1" in str(ex)


def test_multiple_failures():
    abc = string("a") | string("b") | string("c")

    with pytest.raises(ParseError) as err:
        abc.parse("d")

    ex = err.value
    assert ex.expected == frozenset(["a", "b", "c"])
    assert str(ex) == "expected one of 'a', 'b', 'c' at 0:0"


def test_generate_backtracking():
    @generate
    def xy():
        yield string("x")
        yield string("y")
        assert False

    parser = xy | string("z")
    # should not finish executing xy()
    assert parser.parse("z") == "z"


def test_or():
    x_or_y = string("x") | string("y")

    assert x_or_y.parse("x") == "x"
    assert x_or_y.parse("y") == "y"


def test_or_with_then():
    parser = (string("\\") >> string("y")) | string("z")
    assert parser.parse("\\y") == "y"
    assert parser.parse("z") == "z"

    with pytest.raises(ParseError):
        parser.parse("\\z")


def test_many():
    letters = letter.many()
    assert letters.parse("x") == ["x"]
    assert letters.parse("xyz") == ["x", "y", "z"]
    assert letters.parse("") == []

    with pytest.raises(ParseError):
        letters.parse("1")


def test_many_with_then():
    parser = string("x").many() >> string("y")
    assert parser.parse("y") == "y"
    assert parser.parse("xy") == "y"
    assert parser.parse("xxxxxy") == "y"


def test_times_zero():
    zero_letters = letter.times(0)
    assert zero_letters.parse("") == []

    with pytest.raises(ParseError):
        zero_letters.parse("x")


def test_times():
    three_letters = letter.times(3)
    assert three_letters.parse("xyz") == ["x", "y", "z"]

    with pytest.raises(ParseError):
        three_letters.parse("xy")
    with pytest.raises(ParseError):
        three_letters.parse("xyzw")


def test_times_with_then():
    then_digit = letter.times(3) >> digit
    assert then_digit.parse("xyz1") == "1"

    with pytest.raises(ParseError):
        then_digit.parse("xy1")
    with pytest.raises(ParseError):
        then_digit.parse("xyz")
    with pytest.raises(ParseError):
        then_digit.parse("xyzw")


def test_times_with_min_and_max():
    some_letters = letter.times(2, 4)

    assert some_letters.parse("xy") == ["x", "y"]
    assert some_letters.parse("xyz") == ["x", "y", "z"]
    assert some_letters.parse("xyzw") == ["x", "y", "z", "w"]

    with pytest.raises(ParseError):
        some_letters.parse("x")
    with pytest.raises(ParseError):
        some_letters.parse("xyzwv")


def test_times_with_min_and_max_and_then():
    then_digit = letter.times(2, 4) >> digit

    assert then_digit.parse("xy1") == "1"
    assert then_digit.parse("xyz1") == "1"
    assert then_digit.parse("xyzw1") == "1"

    with pytest.raises(ParseError):
        then_digit.parse("xy")
    with pytest.raises(ParseError):
        then_digit.parse("xyzw")
    with pytest.raises(ParseError):
        then_digit.parse("xyzwv1")
    with pytest.raises(ParseError):
        then_digit.parse("x1")


def test_at_most():
    ab = string("ab")
    assert ab.at_most(2).parse("") == []
    assert ab.at_most(2).parse("ab") == ["ab"]
    assert ab.at_most(2).parse("abab") == ["ab", "ab"]
    with pytest.raises(ParseError):
        ab.at_most(2).parse("ababab")


def test_at_least():
    ab = string("ab")
    assert ab.at_least(2).parse("abab") == ["ab", "ab"]
    assert ab.at_least(2).parse("ababab") == ["ab", "ab", "ab"]
    with pytest.raises(ParseError):
        ab.at_least(2).parse("")
    with pytest.raises(ParseError):
        ab.at_least(2).parse("ab")


def test_until():

    until = string("s").until(string("x"))

    s = "ssssx"
    assert until.parse_partial(s) == (4 * ["s"], "x")
    assert seq(until, string("x")).parse(s) == [4 * ["s"], "x"]
    assert until.then(string("x")).parse(s) == "x"

    s = "ssssxy"
    assert until.parse_partial(s) == (4 * ["s"], "xy")
    assert seq(until, string("x")).parse_partial(s) == ([4 * ["s"], "x"], "y")
    assert until.then(string("x")).parse_partial(s) == ("x", "y")

    with pytest.raises(ParseError):
        until.parse("ssssy")
    with pytest.raises(ParseError):
        until.parse("xssssxy")

    assert until.parse_partial("xxx") == ([], "xxx")

    until = regex(".").until(string("x"))
    assert until.parse_partial("xxxx") == ([], "xxxx")


def test_until_with_consume_other():

    until = string("s").until(string("x"), consume_other=True)

    assert until.parse("ssssx") == 4 * ["s"] + ["x"]
    assert until.parse_partial("ssssxy") == (4 * ["s"] + ["x"], "y")

    assert until.parse_partial("xxx") == (["x"], "xx")

    with pytest.raises(ParseError):
        until.parse("ssssy")
    with pytest.raises(ParseError):
        until.parse("xssssxy")


def test_until_with_min():

    until = string("s").until(string("x"), min=3)

    assert until.parse_partial("sssx") == (3 * ["s"], "x")
    assert until.parse_partial("sssssx") == (5 * ["s"], "x")

    with pytest.raises(ParseError):
        until.parse_partial("ssx")


def test_until_with_max():

    # until with max
    until = string("s").until(string("x"), max=3)

    assert until.parse_partial("ssx") == (2 * ["s"], "x")
    assert until.parse_partial("sssx") == (3 * ["s"], "x")

    with pytest.raises(ParseError):
        until.parse_partial("ssssx")


def test_until_with_min_max():

    until = string("s").until(string("x"), min=3, max=5)

    assert until.parse_partial("sssx") == (3 * ["s"], "x")
    assert until.parse_partial("sssssx") == (5 * ["s"], "x")

    with pytest.raises(ParseError) as cm:
        until.parse_partial("ssx")
    assert cm.value.args[0] == frozenset({"at least 3 items; got 2 item(s)"})
    with pytest.raises(ParseError) as cm:
        until.parse_partial("ssssssx")
    assert cm.value.args[0] == frozenset({"at most 5 items"})


def test_optional():
    p = string("a").optional()
    assert p.parse("a") == "a"
    assert p.parse("") == None
    p = string("a").optional("b")
    assert p.parse("a") == "a"
    assert p.parse("") == "b"


def test_sep_by():
    digit_list = digit.map(int).sep_by(string(","))

    assert digit_list.parse("1,2,3,4") == [1, 2, 3, 4]
    assert digit_list.parse("9,0,4,7") == [9, 0, 4, 7]
    assert digit_list.parse("3,7") == [3, 7]
    assert digit_list.parse("8") == [8]
    assert digit_list.parse("") == []

    with pytest.raises(ParseError):
        digit_list.parse("8,")
    with pytest.raises(ParseError):
        digit_list.parse(",9")
    with pytest.raises(ParseError):
        digit_list.parse("82")
    with pytest.raises(ParseError):
        digit_list.parse("7.6")


def test_sep_by_empty_results_are_independent():
    for parser in (digit.sep_by(string(",")), digit.sep_by(string(","), max=0)):
        first = parser.parse("")
        first.append("changed")
        assert parser.parse("") == []


def test_sep_by_with_min_and_max():
    digit_list = digit.map(int).sep_by(string(","), min=2, max=4)

    assert digit_list.parse("1,2,3,4") == [1, 2, 3, 4]
    assert digit_list.parse("9,0,4,7") == [9, 0, 4, 7]
    assert digit_list.parse("3,7") == [3, 7]

    with pytest.raises(ParseError):
        digit_list.parse("8")
    with pytest.raises(ParseError):
        digit_list.parse("")
    with pytest.raises(ParseError):
        digit_list.parse("8,")
    with pytest.raises(ParseError):
        digit_list.parse(",9")
    with pytest.raises(ParseError):
        digit_list.parse("82")
    with pytest.raises(ParseError):
        digit_list.parse("7.6")
    assert digit.sep_by(string(","), max=0).parse("") == []


def test_add():
    assert (letter + digit).parse("a1") == "a1"


def test_multiply():
    assert (letter * 3).parse("abc") == ["a", "b", "c"]


def test_multiply_range():
    assert (letter * range(1, 2)).parse("a") == ["a"]
    with pytest.raises(ParseError):
        (letter * range(1, 2)).parse("aa")


# Primitives
def test_alt():
    with pytest.raises(ParseError):
        alt().parse("")
    assert alt(letter, digit).parse("a") == "a"
    assert alt(letter, digit).parse("1") == "1"
    with pytest.raises(ParseError):
        alt(letter, digit).parse(".")


def test_seq():
    empty_seq = seq()
    assert empty_seq.parse("") == []
    parsed1 = empty_seq.parse("")
    parsed2 = empty_seq.parse("")
    assert parsed1 is not parsed2
    assert seq(letter).parse("a") == ["a"]
    assert seq(letter, digit).parse("a1") == ["a", "1"]
    with pytest.raises(ParseError):
        seq(letter, digit).parse("1a")


def test_seq_kwargs():
    assert seq(first_name=regex(r"\S+") << whitespace, last_name=regex(r"\S+")).parse("Jane Smith") == {
        "first_name": "Jane",
        "last_name": "Smith",
    }


def test_seq_kwargs_fail():
    with pytest.raises(ParseError):
        seq(a=string("a")).parse("b")


def test_seq_kwargs_error():
    with pytest.raises(ValueError):
        seq(string("a"), b=string("b"))


def test_test_char():
    ascii = parsy_test_char(lambda c: ord(c) < 128, "ascii character")
    assert ascii.parse("a") == "a"
    with pytest.raises(ParseError) as err:
        ascii.parse("☺")
    ex = err.value
    assert str(ex) == """expected 'ascii character' at 0:0"""

    with pytest.raises(ParseError) as err:
        ascii.parse("")
    ex = err.value
    assert str(ex) == """expected 'ascii character' at 0:0"""


def test_char_from_str():
    ab = char_from("ab")
    assert ab.parse("a") == "a"
    assert ab.parse("b") == "b"

    with pytest.raises(ParseError) as err:
        ab.parse("x")

    ex = err.value
    assert str(ex) == """expected '[ab]' at 0:0"""


def test_char_from_bytes():
    ab = char_from(b"ab")
    assert ab.parse(b"a") == b"a"
    assert ab.parse(b"b") == b"b"

    with pytest.raises(ParseError) as err:
        ab.parse(b"x")

    ex = err.value
    assert str(ex) == """expected b'[ab]' at 0"""


def test_string_from():
    titles = string_from("Mr", "Mr.", "Mrs", "Mrs.")
    assert titles.parse("Mr") == "Mr"
    assert titles.parse("Mr.") == "Mr."
    assert (titles + string(" Hyde")).parse("Mr. Hyde") == "Mr. Hyde"
    with pytest.raises(ParseError) as err:
        titles.parse("foo")

    ex = err.value
    assert str(ex) == """expected one of 'Mr', 'Mr.', 'Mrs', 'Mrs.' at 0:0"""


def test_string_from_transform():
    titles = string_from("Mr", "Mr.", "Mrs", "Mrs.", transform=lambda s: s.lower())
    assert titles.parse("mr") == "Mr"
    assert titles.parse("mr.") == "Mr."
    assert titles.parse("MR") == "Mr"
    assert titles.parse("MR.") == "Mr."


def test_peek():
    assert peek(any_char).parse_partial("abc") == ("a", "abc")
    with pytest.raises(ParseError) as err:
        peek(digit).parse("a")
    assert str(err.value) == "expected 'a digit' at 0:0"


def test_any_char():
    assert any_char.parse("x") == "x"
    assert any_char.parse("\n") == "\n"
    with pytest.raises(ParseError):
        any_char.parse("")


def test_whitespace():
    assert whitespace.parse("\n") == "\n"
    assert whitespace.parse(" ") == " "
    with pytest.raises(ParseError):
        whitespace.parse("x")


def test_letter():
    assert letter.parse("a") == "a"
    with pytest.raises(ParseError):
        letter.parse("1")


def test_digit():
    assert digit.parse("¹") == "¹"
    assert digit.parse("2") == "2"
    with pytest.raises(ParseError):
        digit.parse("x")


def test_decimal_digit():
    assert decimal_digit.at_least(1).concat().parse("9876543210") == "9876543210"
    with pytest.raises(ParseError):
        decimal_digit.parse("¹")


def test_line_info():
    @generate
    def foo():
        i = yield line_info
        l = yield any_char
        return (l, i)

    assert foo.many().parse("AB\nCD") == [
        ("A", (0, 0)),
        ("B", (0, 1)),
        ("\n", (0, 2)),
        ("C", (1, 0)),
        ("D", (1, 1)),
    ]


def test_should_fail():
    not_a_digit = digit.should_fail("not a digit") >> regex(r".*")

    assert not_a_digit.parse("a") == "a"
    assert not_a_digit.parse("abc") == "abc"
    assert not_a_digit.parse("a10") == "a10"
    assert not_a_digit.parse("") == ""

    with pytest.raises(ParseError) as err:
        not_a_digit.parse("8")
    assert str(err.value) == "expected 'not a digit' at 0:0"

    with pytest.raises(ParseError):
        not_a_digit.parse("8ab")


def test_from_enum_string():
    class Pet(enum.Enum):
        CAT = "cat"
        DOG = "dog"

    pet = from_enum(Pet)
    assert pet.parse("cat") == Pet.CAT
    assert pet.parse("dog") == Pet.DOG
    with pytest.raises(ParseError):
        pet.parse("foo")


def test_from_enum_int():
    class Position(enum.Enum):
        FIRST = 1
        SECOND = 2

    position = from_enum(Position)
    assert position.parse("1") == Position.FIRST
    assert position.parse("2") == Position.SECOND
    with pytest.raises(ParseError):
        position.parse("foo")


def test_from_enum_transform():
    class Pet(enum.Enum):
        CAT = "cat"
        DOG = "dog"

    pet = from_enum(Pet, transform=lambda s: s.lower())
    assert pet.parse("cat") == Pet.CAT
    assert pet.parse("CAT") == Pet.CAT


# -- Tests for parser tokens

# Tests that ensure that `.parse` can handle an arbitrary list of tokens,
# rather than a string.

# Some opaque objects we will use in our stream:
START = object()
STOP = object()


def test_test_item():
    start_stop = parsy_test_item(lambda i: i in [START, STOP], "START/STOP")
    assert start_stop.parse([START]) == START
    assert start_stop.parse([STOP]) == STOP
    with pytest.raises(ParseError) as err:
        start_stop.many().parse([START, "hello"])

    ex = err.value
    assert str(ex) == "expected one of 'EOF', 'START/STOP' at 1"
    assert ex.expected == {"EOF", "START/STOP"}
    assert ex.index == 1


def test_match_item():
    assert match_item(START).parse([START]) == START
    with pytest.raises(ParseError) as err:
        match_item(START, "START").parse([])

    ex = err.value
    assert str(ex) == "expected 'START' at 0"


def test_parse_tokens():
    other_vals = parsy_test_item(lambda i: i not in [START, STOP], "not START/STOP")

    bracketed = match_item(START) >> other_vals.many() << match_item(STOP)
    stream = [START, "hello", 1, 2, "goodbye", STOP]
    result = bracketed.parse(stream)
    assert result == ["hello", 1, 2, "goodbye"]


def test_index():
    @generate
    def foo():
        i = yield index
        l = yield letter
        return (l, i)

    assert foo.many().parse(["A", "B"]) == [("A", 0), ("B", 1)]


# -- End tests for parser tokens


# Utils tests:


def test_line_info_at():
    text = "abc\ndef"
    assert line_info_at(text, 0) == (0, 0)
    assert line_info_at(text, 2) == (0, 2)
    assert line_info_at(text, 3) == (0, 3)
    assert line_info_at(text, 4) == (1, 0)
    assert line_info_at(text, 7) == (1, 3)
    with pytest.raises(ValueError):
        line_info_at(text, 8)


# forward_declaration tests:


def test_forward_declaration_1():
    # This is the example from the docs
    expr = forward_declaration()
    with pytest.raises(ValueError):
        expr.parse("()")

    with pytest.raises(ValueError):
        expr.parse_partial("()")

    simple = regex("[0-9]+").map(int)
    group = string("(") >> expr.sep_by(string(" ")) << string(")")
    expr.become(simple | group)

    assert expr.parse("(0 1 (2 3))") == [0, 1, [2, 3]]


def test_forward_declaration_2():
    # Simplest example I could think of
    expr = forward_declaration()
    expr.become(string("A") + expr | string("Z"))

    assert expr.parse("Z") == "Z"
    assert expr.parse("AZ") == "AZ"
    assert expr.parse("AAAAAZ") == "AAAAAZ"

    with pytest.raises(ParseError):
        expr.parse("A")

    with pytest.raises(ParseError):
        expr.parse("B")

    assert expr.parse_partial("AAZXX") == ("AAZ", "XX")


def test_forward_declaration_cant_become_twice():
    dec = forward_declaration()
    other = string("X")
    dec.become(other)

    with pytest.raises((AttributeError, TypeError)):
        dec.become(other)


if __name__ == "__main__":
    unittest.main()
