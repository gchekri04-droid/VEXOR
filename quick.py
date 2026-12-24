"""Answers VEXOR can work out by itself, instantly: sums and unit conversions.

Small AI models often get sums wrong, so these never go to the AI brain.
handle(text) returns a reply, or None if the text is something else.
"""
import ast
import math
import operator
import re

# ---------- sums ----------
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}
ASK = re.compile(r"^(?:what(?:'s| is)|whats|calculate|calc|work out|compute|how much is)\s+", re.I)


def _value(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_value(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        a, b = _value(node.left), _value(node.right)
        if isinstance(node.op, ast.Pow) and (abs(b) > 100 or abs(a) > 1e6):
            raise ValueError("too big")
        return OPS[type(node.op)](a, b)
    raise ValueError("not a sum")


def number(x):
    """1234.5 -> '1,234.5', without endless decimals."""
    if isinstance(x, float) and x.is_integer() and abs(x) < 1e15:
        x = int(x)
    if isinstance(x, int):
        return f"{x:,}"
    if x and (abs(x) < 0.001 or abs(x) >= 1e15):
        return f"{x:.4g}"
    return f"{x:,.4f}".rstrip("0").rstrip(".")


def calculate(text):
    t = ASK.sub("", text.strip().rstrip("?=. ")).lower()
    t = re.sub(r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+", r"\1/100*", t)
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    for word, sign in ((r"\bplus\b", "+"), (r"\bminus\b", "-"), (r"\b(?:times|multiplied by)\b", "*"),
                       (r"\b(?:divided by|over)\b", "/"), ("×", "*"), ("÷", "/"), (r"\^", "**"),
                       (r"(?<=\d)\s*x\s*(?=\d)", "*")):
        t = re.sub(word, sign, t)
    t = t.strip()
    if len(t) > 100 or not re.fullmatch(r"[\d\s.+\-*/%()]+", t) or not re.search(r"\d\s*[)]*\s*[-+*/%]", t):
        return None
    if re.fullmatch(r"\d+(-\d+|[-/]\d+[-/]\d+)", t) and not ASK.match(text.strip()):
        return None  # "24/12/2026" or "555-1234" on its own is a date or a code, not a sum
    try:
        result = _value(ast.parse(t, mode="eval").body)
        if isinstance(result, complex) or not math.isfinite(result):
            return None
    except ZeroDivisionError:
        return "You can't divide by zero."
    except (SyntaxError, ValueError, OverflowError):
        return None
    return f"{number(result)}"


# ---------- units: name -> (kind, how many base units, label) ----------
UNITS = {}
for kind, rows in {
    "pressure": (("bar", 1e5, "bar bars"), ("mbar", 100, "mbar millibar millibars"), ("psi", 6894.757293, "psi"),
                 ("kPa", 1e3, "kpa kilopascal kilopascals"), ("MPa", 1e6, "mpa megapascal megapascals"),
                 ("Pa", 1, "pa pascal pascals"), ("atm", 101325, "atm atmosphere atmospheres")),
    "length": (("mm", .001, "mm millimeter millimeters millimetre millimetres"),
               ("cm", .01, "cm centimeter centimeters centimetre centimetres"),
               ("m", 1, "m meter meters metre metres"),
               ("km", 1000, "km kilometer kilometers kilometre kilometres"),
               ("in", .0254, "in inch inches"), ("ft", .3048, "ft foot feet"), ("yd", .9144, "yd yard yards"),
               ("mi", 1609.344, "mi mile miles")),
    "weight": (("g", .001, "g gram grams"), ("kg", 1, "kg kgs kilo kilos kilogram kilograms"),
               ("t", 1000, "tonne tonnes"), ("lb", .45359237, "lb lbs pound pounds"),
               ("oz", .028349523125, "oz ounce ounces")),
    "volume": (("ml", .001, "ml milliliter milliliters millilitre millilitres"),
               ("L", 1, "l liter liters litre litres"), ("m³", 1000, "m3 m³"),
               ("US gal", 3.785411784, "gal gallon gallons")),
    "flow": (("L/min", 1, "l/min lpm"), ("m³/h", 1000 / 60, "m3/h m³/h"), ("US gpm", 3.785411784, "gpm")),
    "power": (("W", 1, "w watt watts"), ("kW", 1e3, "kw kilowatt kilowatts"), ("MW", 1e6, "mw megawatt megawatts"),
              ("hp", 745.6998716, "hp horsepower")),
    "torque": (("N·m", 1, "nm n·m newton-meters newton-metres"), ("lb·ft", 1.3558179483, "lbft lb-ft ft-lb ftlb")),
    "speed": (("km/h", 1 / 3.6, "km/h kmh kph"), ("mph", .44704, "mph"), ("m/s", 1, "m/s")),
}.items():
    for label, factor, names in rows:
        for n in names.split():
            UNITS[n] = (kind, factor, label)
TEMPS = {"c": "C", "°c": "C", "celsius": "C", "centigrade": "C", "f": "F", "°f": "F", "fahrenheit": "F",
         "k": "K", "kelvin": "K"}
TO_C = {"C": lambda x: x, "F": lambda x: (x - 32) / 1.8, "K": lambda x: x - 273.15}
FROM_C = {"C": lambda x: x, "F": lambda x: x * 1.8 + 32, "K": lambda x: x + 273.15}
SHOW_T = {"C": "°C", "F": "°F", "K": "K"}
_U = r"(?:degrees?\s+)?([a-z°³·/3-]+)"
CONVERT = re.compile(r"^(?:convert\s+|what(?:'s| is)\s+|whats\s+)?(-?[\d,]*\.?\d+)\s*" + _U +
                     r"\s+(?:in|to|into|as)\s+" + _U + "$", re.I)
HOW_MANY = re.compile(r"^how many\s+" + _U + r"\s+(?:are\s+)?(?:in|is)\s+(?:an?\s+)?(-?[\d,]*\.?\d+)?\s*" + _U + "$", re.I)


def _tidy(x):
    """Two decimals are enough for bigger numbers; small ones keep 5 digits."""
    return round(x, 2) if abs(x) >= 10 else float(f"{x:.5g}")


def convert(text):
    t = text.strip().rstrip("?. ")
    m = CONVERT.match(t)
    if m:
        value, a, b = m.groups()
    else:
        m = HOW_MANY.match(t)
        if not m:
            return None
        b, value, a = m.groups()
    value, a, b = float((value or "1").replace(",", "")), a.lower(), b.lower()
    if a in TEMPS and b in TEMPS:
        a, b = TEMPS[a], TEMPS[b]
        return f"{number(value)} {SHOW_T[a]} = {number(round(FROM_C[b](TO_C[a](value)), 2))} {SHOW_T[b]}"
    if a not in UNITS or b not in UNITS:
        return None
    (ka, fa, la), (kb, fb, lb) = UNITS[a], UNITS[b]
    if ka != kb:
        return f"I can't turn {la} into {lb}: one is {ka}, the other is {kb}."
    return f"{number(value)} {la} = {number(_tidy(value * fa / fb))} {lb}"


def handle(text):
    return convert(text) or calculate(text)
