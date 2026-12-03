"""Tests for the WiFi-Box message signing (protocol.py).

protocol.py has no Home Assistant import, so it is loaded straight from its file:
these tests need neither Home Assistant nor a box.

Expected digests come from scr34m's algorithm (centrometal-reverse-engineering,
centrometal.py): HMAC-SHA1 keyed with password + (KEY1..KEY4)[len(password):], over the
compact JSON of the message without `_sign`.
"""

import importlib.util
import json
from pathlib import Path

import pytest

_PATH = Path(__file__).parent.parent / "custom_components" / "centrometal_wifibox" / "protocol.py"
_spec = importlib.util.spec_from_file_location("wifibox_protocol", _PATH)
protocol = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(protocol)

PASSWORD = "TESTPASS"
KEY = protocol.sign_key(PASSWORD)


def test_key_is_password_then_end_of_firmware_key():
    assert KEY == b"TESTPASS" + b"158208e84665e0158208e84665e065e0158208e8"[8:]
    assert len(KEY) == 40


def test_firmware_key_matches_key1_to_key4():
    assert protocol.FIRMWARE_KEY == "158208e846" + "65e0158208" + "e84665e065" + "e0158208e8"


def test_build_refresh():
    assert protocol.build(KEY, [("REFRESH", 0), ("srvMsgId", 5)]) == (
        '{"REFRESH":0,"srvMsgId":5,"_sign":"bb7dff66ddaa956b79f3fd0bfced422ad8c26ab7"}'
    )


def test_build_sync_ack_keeps_order_and_string_srv_msg_id():
    out = protocol.build(
        KEY,
        [("_sync_ACK", "ok"), ("clMsgId", 4), ("_token", "abcDEF123"), ("srvMsgId", "2")],
    )
    assert out == (
        '{"_sync_ACK":"ok","clMsgId":4,"_token":"abcDEF123","srvMsgId":"2",'
        '"_sign":"891441cb3e18d87d4b17036a03a5f79c6bc43b64"}'
    )
    assert list(json.loads(out)) == ["_sync_ACK", "clMsgId", "_token", "srvMsgId", "_sign"]


def test_verify_box_message():
    raw = ('{"B_Tk1":65.3,"B_STATE":"OFF","clMsgId":15744333,'
           '"_sign":"5ca217faa46e154e4fb832d6a7aca22d36b800b4"}')
    assert protocol.verify(KEY, raw) is True


def test_verify_detects_wrong_password_and_tampering():
    raw = ('{"B_Tk1":65.3,"B_STATE":"OFF","clMsgId":15744333,'
           '"_sign":"5ca217faa46e154e4fb832d6a7aca22d36b800b4"}')
    assert protocol.verify(protocol.sign_key("OTHERPWD"), raw) is False
    assert protocol.verify(KEY, raw.replace("65.3", "65.4")) is False


def test_verify_without_sign():
    assert protocol.verify(KEY, '{"B_Tk1":65.3}') is None


@pytest.mark.parametrize(
    "fields",
    [
        [("CMD", 1), ("srvMsgId", 12)],
        [("SCCMD", 1), ("srvMsgId", 13)],
        [("RSTAT", "ALL"), ("srvMsgId", 14)],
        [("PING_ACK", 1), ("srvMsgId", "15")],
    ],
)
def test_round_trip(fields):
    assert protocol.verify(KEY, protocol.build(KEY, fields)) is True


def test_sign_first_field():
    body = '{"B_Tk1":65.3}'
    sign = protocol.digest(KEY, body)
    assert protocol.verify(KEY, '{"_sign":"%s","B_Tk1":65.3}' % sign) is True
