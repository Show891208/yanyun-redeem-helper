import pytest

from coupon_source import parse_codes

SITE_HTML = """
<script>
const DATA = [
  { date: "8/6", codes: ["WWM20261114"] },
  { date: "12/11", codes: ["XKQTCC3TCA","mwjnxpwxmc"] },
  { date: "12/27", codes: ["RSHX8JMPJRN｜限量"," DYWFCXFKCX "] },
];

const KEY = "wwm-codes-done";
const other = { codes: ["NOTFROMDATA"] };
</script>
"""


def test_parse_codes_returns_every_code_in_data_order():
    assert parse_codes(SITE_HTML) == [
        "WWM20261114",
        "XKQTCC3TCA",
        "mwjnxpwxmc",
        "RSHX8JMPJRN",
        "DYWFCXFKCX",
    ]


def test_parse_codes_ignores_codes_outside_data_block():
    assert "NOTFROMDATA" not in parse_codes(SITE_HTML)


def test_parse_codes_raises_when_data_block_missing():
    with pytest.raises(ValueError):
        parse_codes("<html><body>改版了</body></html>")


def test_parse_codes_raises_when_data_has_no_codes():
    with pytest.raises(ValueError):
        parse_codes("<script>const DATA = [\n];</script>")
