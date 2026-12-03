"""Provider-free investing lessons; no issuer-specific claims or generated targets."""
import re

LESSONS=[
    (r'technical.*fundamental|fundamental.*technical|business fundamentals.*momentum',
     'Technical analysis studies prices, volume, trends and momentum. Fundamental analysis studies a business, its financial statements and valuation. Strong business performance and strong technical momentum describe different evidence; neither guarantees attractive returns at a particular price.'),
    (r'fcff|fcfe|wacc|cost of equity|enterprise.*equity',
     'FCFF is cash flow available to debt and equity capital and is discounted at WACC; bridge enterprise value to equity using explicit cash, debt and other claims. FCFE is cash flow available to equity and uses cost of equity. Operating cash flow minus capex is not automatically either measure: financing, taxes and accounting classification matter.'),
    (r'margin of safety',
     'A desired margin of safety discounts an estimated intrinsic value: threshold = value × (1 − discount). A 20% discount to value 100 gives 80; upside from 80 to 100 is 25%, because the denominator differs. The calculation is only as useful as the underlying valuation.'),
    (r'reverse.*dcf|growth assumptions.*justify|implied growth',
     'Reverse DCF solves the constant growth assumption that matches a selected dated price while holding the remaining model assumptions fixed. It is not the market’s actual consensus. Use the reverse-DCF workspace with explicit cash flow, discount rate, terminal growth, shares and any enterprise bridge.'),
    (r'dividend discount',
     'A stable dividend discount model values next annual per-share dividend divided by cost of equity minus perpetual dividend growth. Cost of equity must exceed growth. The model may be inappropriate for nonpayers or unstable dividend policies.'),
    (r'multiples|relative valuation|industries|profitable.*overvalued|business quality.*valuation',
     'Business profitability and investment valuation are different questions: a strong business can be expensive under selected growth and risk assumptions. Multiples reflect differences in growth, risk, leverage, accounting and industry economics. A low P/E alone does not imply a better investment; negative earnings make ordinary P/E unsuitable.'),
    (r'dcf|discounted cash flow|discount rate|terminal value|intrinsic value|cash flow assumptions|time value',
     'DCF discounts projected cash flows and terminal value to the valuation date. For positive cash flows, a higher discount rate generally lowers present value. Terminal value can dominate the estimate, especially when discount rate approaches terminal growth. Intrinsic value is conditional on assumptions; market price is a dated observation. Scenario and sensitivity analysis expose uncertainty rather than guarantee a target.'),
]


def lesson(question):
    if not re.search(r'\bexplain\b|\bwhat is the difference\b|\bhow does\b|\bwhy (?:can|should)\b|\bteach\b',question,re.I):return None
    return next((text for pattern,text in LESSONS if re.search(pattern,question,re.I)),None)
