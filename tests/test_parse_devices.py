"""Import of external printer databases (devices.xml and reinkpy TOML)."""

import textwrap
import xml.etree.ElementTree as ET

import pytest

from parse_devices import (
    equal_dicts,
    generate_config_from_toml,
    generate_config_from_xml,
    normalize_config,
    ordinal,
    parse_waste_reset_commit,
    text_to_bytes,
    text_to_dict,
    to_ranges,
)


class TestHelpers:
    def test_to_ranges(self):
        assert list(to_ranges([5, 1, 2, 3, 7, 6])) == [(1, 3), (5, 7)]

    def test_text_to_bytes_short_list(self):
        assert text_to_bytes("1a 1b 30") == [0x1A, 0x1B, 0x30]

    def test_text_to_bytes_long_run_becomes_range(self):
        assert text_to_bytes("c0 c1 c2 c3 c4 c5 c6") == range(0xC0, 0xC7)

    def test_text_to_bytes_six_values_stay_a_list(self):
        assert text_to_bytes("c0 c1 c2 c3 c4 c5") == list(range(0xC0, 0xC6))

    def test_text_to_dict_pairs(self):
        assert text_to_dict("18 00 2e 5e") == {0x18: 0, 0x2E: 0x5E}

    @pytest.mark.parametrize("n, text", [
        (1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"),
        (11, "11th"), (12, "12th"), (13, "13th"), (21, "21st"), (112, "112th"),
    ])
    def test_ordinal(self, n, text):
        assert ordinal(n) == text

    def test_equal_dicts_ignores_keys(self):
        assert equal_dicts({"a": 1, "x": 2}, {"a": 1, "x": 3}, ["x"])
        assert not equal_dicts({"a": 1}, {"a": 1, "b": 2}, [])


def reset_element(close_xml):
    return ET.fromstring(f"<reset>18 00{close_xml}</reset>")


VALID_CLOSE = (
    "<close><query>0x100 $f</query><var>$f: $f 0xFE &amp;</var>"
    "<write>0x100 $f</write></close>"
)


class TestParseWasteResetCommit:
    def test_no_close_gives_empty_mapping(self):
        assert parse_waste_reset_commit(reset_element("")) == {}

    def test_valid_close(self):
        assert parse_waste_reset_commit(reset_element(VALID_CLOSE)) == {
            0x100: 0xFE}

    @pytest.mark.parametrize("close", [
        # write to another address than the one queried
        "<close><query>0x100 $f</query><var>$f: $f 0xFE &amp;</var>"
        "<write>0x101 $f</write></close>",
        # an operation other than AND
        "<close><query>0x100 $f</query><var>$f: $f 0xFE |</var>"
        "<write>0x100 $f</write></close>",
        # mask wider than a byte
        "<close><query>0x100 $f</query><var>$f: $f 0x1FE &amp;</var>"
        "<write>0x100 $f</write></close>",
        # steps in another order
        "<close><var>$f: $f 0xFE &amp;</var><query>0x100 $f</query>"
        "<write>0x100 $f</write></close>",
        # attribute on the close element
        "<close x='1'><query>0x100 $f</query><var>$f: $f 0xFE &amp;</var>"
        "<write>0x100 $f</write></close>",
        # same address closed twice
        VALID_CLOSE + VALID_CLOSE,
    ])
    def test_anything_unexpected_is_refused(self, close):
        assert parse_waste_reset_commit(reset_element(close)) is None


SAMPLE_XML = textwrap.dedent("""\
    <devices>
      <printers>
        <printer short="XP-999" title="Epson XP-999" model="XP-999"
                 specs="SPEC1"/>
        <printer short="XP-888" title="Epson XP-888" model="XP-888"
                 specs="SPEC2"/>
      </printers>
      <SPEC1>
        <service><factory>19 07</factory><keyword>4E 62 73 6A 63 62 7A 62</keyword></service>
        <serial>c0 c1 c2 c3 c4 c5 c6 c7 c8 c9</serial>
        <waste>
          <query><counter><entry>18 19</entry><entry>1e</entry><max>7350</max></counter><counter>1a 1b 22<max>3434</max></counter></query>
          <reset>18 00 19 00 1e 00 2e 5e<close><query>0x100 $f</query><var>$f: $f 0xFE &amp;</var><write>0x100 $f</write></close></reset>
        </waste>
        <information><report>
          <number><name>Ink replacement counter %-% Black % (BL)</name><registers>2a</registers></number>
          <number><name>Total print % BL</name><registers>ab aa</registers></number>
        </report></information>
      </SPEC1>
      <SPEC2>
        <waste><reset>18 00<close><query>0x100 $f</query><var>$f: $f 0xFE |</var><write>0x100 $f</write></close></reset></waste>
      </SPEC2>
    </devices>
""")


class TestGenerateConfigFromXml:
    @pytest.fixture
    def xml_file(self, tmp_path):
        path = tmp_path / "sample.xml"
        path.write_text(SAMPLE_XML)
        return str(path)

    def test_full_model(self, xml_file):
        config = generate_config_from_xml(xml_file)
        assert config["XP-999"] == {
            "read_key": [0x19, 0x07],
            "write_key": b"Maribaya",
            "serial_number": range(0xC0, 0xCA),
            "main_waste": {"oids": [0x18, 0x19, 0x1E], "divider": 73.5},
            "borderless_waste": {"oids": [0x1A, 0x1B, 0x22], "divider": 34.34},
            "raw_waste_reset": {0x18: 0, 0x19: 0, 0x1E: 0, 0x2E: 0x5E},
            "waste_reset_commit": {0x100: 0xFE},
            "stats": {"Total print - Black": [0xAB, 0xAA]},
            "ink_replacement_counters": {"Black": {"BL": 0x2A}},
        }

    def test_unsupported_close_disables_the_reset(self, xml_file):
        config = generate_config_from_xml(xml_file)
        assert "waste_reset_commit" not in config["XP-888"]
        assert "waste reset disabled" in config["XP-888"][
            "waste_reset_commit_error"]

    def test_filter_by_model(self, xml_file):
        assert list(generate_config_from_xml(
            xml_file, printer_model="XP-888")) == ["XP-888"]

    def test_invalid_file_gives_empty_config(self, tmp_path):
        path = tmp_path / "broken.xml"
        path.write_text("<devices>")
        assert generate_config_from_xml(str(path)) == {}


SAMPLE_TOML = textwrap.dedent("""\
    [[EPSON]]
    models = ["XP-999", "XP-998"]
    rkey = 0x0719
    wkey1 = "Maribaya"
    mem = [{addr = [24, 25], reset = [0, 94]}, {addr = [30]}]

    [[EPSON]]
    models = []
""")


class TestGenerateConfigFromToml:
    def test_model(self, tmp_path):
        path = tmp_path / "sample.toml"
        path.write_text(SAMPLE_TOML)
        assert generate_config_from_toml(str(path)) == {
            "XP-999": {
                "alias": ["XP-998"],
                "read_key": [0x19, 0x07],
                "write_key": b"Maribaya",
                "raw_waste_reset": {24: 0, 25: 94, 30: 0},
            }
        }

    def test_invalid_file_gives_empty_config(self, tmp_path):
        path = tmp_path / "broken.toml"
        path.write_text("models = [")
        assert generate_config_from_toml(str(path)) == {}

    @pytest.mark.xfail(strict=True, reason=(
        "upstream bug: a 'wkey' entry gives a str write_key, while every "
        "other path (and EpsonPrinter.caesar) needs bytes"))
    def test_wkey_gives_bytes_like_wkey1(self, tmp_path):
        path = tmp_path / "wkey.toml"
        path.write_text(
            '[[EPSON]]\nmodels = ["XP-999"]\nwkey = "Nbsjcbzb"\n')
        config = generate_config_from_toml(str(path))
        assert config["XP-999"]["write_key"] == b"Maribaya"


class TestNormalizeConfig:
    def test_names_aliases_and_maintenance_levels(self):
        entry = {"read_key": [1, 2], "write_key": b"k",
                 "raw_waste_reset": {10: 0, 11: 94}}
        config = {
            "Epson XP-100/200": dict(entry),
            "XP-300": dict(entry),
            "NoKey": {"read_key": [1, 1]},
        }
        assert normalize_config(config) == {
            "XP-100": {
                **entry,
                "alias": ["XP-200", "XP-300"],
                "stats": {
                    "Maintenance required level of 1st waste ink counter":
                        [11],
                },
            }
        }
