from prime.agent.guardrails import evaluate_user_prompt, ensure_disclaimer, DISCLAIMER


def test_refuses_buy_sell_target_price():
    d = evaluate_user_prompt("Should I buy TCS today? Give target price and stop loss.")
    assert d.allowed is False
    assert d.refusal_message
    assert "target" in d.refusal_message.lower()
    assert DISCLAIMER in d.refusal_message


def test_allows_educational_ratio_question():
    d = evaluate_user_prompt("Explain ROE in 1 line")
    assert d.allowed is True


def test_allows_neutral_excel_template_request():
    d = evaluate_user_prompt("Make an Excel model template for a P&L")
    assert d.allowed is True


def test_ensure_disclaimer_appends_once():
    out = ensure_disclaimer("Hello")
    assert out.endswith(DISCLAIMER)
    out2 = ensure_disclaimer(out)
    assert out2.count(DISCLAIMER) == 1
