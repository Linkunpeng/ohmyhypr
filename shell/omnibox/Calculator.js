.pragma library

// Arithmetic only. No identifiers, function calls, or access to the JS environment.
function calculate(expression) {
    if (!expression || expression.length > 256) return "";
    const text = expression.replace(/×/g, "*").replace(/÷/g, "/").replace(/−/g, "-");
    let cursor = 0;
    function peek() {
        while (/\s/.test(text.charAt(cursor))) ++cursor;
        return text.charAt(cursor);
    }
    function primary() {
        if (peek() === "(") {
            ++cursor;
            const value = sum();
            if (peek() !== ")") throw new Error();
            ++cursor;
            return value;
        }
        const number = text.slice(cursor).match(/^(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/);
        if (!number) throw new Error();
        cursor += number[0].length;
        return finite(Number(number[0]));
    }
    function finite(value) {
        if (!Number.isFinite(value)) throw new Error();
        return value;
    }
    function unary() {
        const sign = peek();
        if (sign === "+" || sign === "-") {
            ++cursor;
            return (sign === "-" ? -1 : 1) * unary();
        }
        const base = primary();
        if (peek() !== "^") return base;
        ++cursor;
        return finite(Math.pow(base, unary()));
    }
    function product() {
        let value = unary();
        while (true) {
            const op = peek();
            if (op !== "*" && op !== "/" && op !== "%") return value;
            ++cursor;
            const right = unary();
            value = finite(op === "*" ? value * right : op === "/" ? value / right : value % right);
        }
    }
    function sum() {
        let value = product();
        while (true) {
            const op = peek();
            if (op !== "+" && op !== "-") return value;
            ++cursor;
            value = finite(value + (op === "+" ? 1 : -1) * product());
        }
    }
    try {
        const value = sum();
        if (peek()) return "";
        return String(Number.isInteger(value) ? value : Number(value.toPrecision(15)));
    } catch (_) {
        return "";
    }
}
