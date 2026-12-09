"""Voice need entry: parsing rules (no microphone needed) and the form slot."""
import pytest

from app.features.voice.parse import parse


def test_parse_english_sentence():
    d = parse("Beneficiary name Lakshmi, phone 98765 43210, village Hosahalli, 25 kg rice, 5 kg dal and 2 litre oil")
    assert d["ben_name"] == "Lakshmi" and d["ben_phone"] == "9876543210" and d["ben_village"] == "Hosahalli"
    got = {i["name"]: i["qty"] for i in d["items"]}
    assert got == {"Rice (kg)": 25, "Toor dal (kg)": 5, "Cooking oil (litre)": 2}
    assert d["missing"] == []


def test_parse_kannada_and_hindi_words():
    kn = parse("ಹೆಸರು ಲಕ್ಷ್ಮಿ, ಹೊಸಹಳ್ಳಿ ಗ್ರಾಮ, 10 ಕೆಜಿ ಅಕ್ಕಿ ಮತ್ತು ಎರಡು ಲೀಟರ್ ಎಣ್ಣೆ")
    assert kn["ben_village"] == "ಹೊಸಹಳ್ಳಿ"
    assert {i["name"]: i["qty"] for i in kn["items"]} == {"Rice (kg)": 10, "Cooking oil (litre)": 2}
    hi = parse("नाम सीता, गांव रामपुर, 20 किलो चावल और 3 किलो दाल")
    assert {i["name"]: i["qty"] for i in hi["items"]} == {"Rice (kg)": 20, "Toor dal (kg)": 3}


def test_parse_price_and_missing():
    d = parse("2 blankets at 350 rupees")
    assert d["items"] == [{"name": "Blanket", "qty": 2, "unit_cost": 350}]
    assert set(d["missing"]) == {"name", "phone", "village"}


@pytest.mark.features("voice")
def test_voice_box_on_form_and_endpoint(client, as_role):
    as_role("coordinator")
    assert "Say the need" in client.get("/coordinator").text
    r = client.post("/voice/parse", json={"text": "name Ravi, village Kolar, 3 notebooks"})
    assert r.status_code == 200 and r.json()["items"][0]["name"] == "Notebook"
