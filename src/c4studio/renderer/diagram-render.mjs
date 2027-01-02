// c4studio headless renderer: generated from packages/diagram-core by `npm run build`. Do not edit.
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
// \0rolldown/runtime.js
var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __commonJSMin = (cb, mod) => () => (mod || (cb((mod = { exports: {} }).exports, mod, mod.exports), cb = null), mod.exports);
var __copyProps = (to, from, except, desc) => {
	if (from && typeof from === "object" || typeof from === "function") {
		for (let key of __getOwnPropNames(from)) if (!__hasOwnProp.call(to, key) && key !== except) {
			desc = __getOwnPropDesc(from, key);
			__defProp(to, key, {
				get: desc && desc.get && !desc.configurable ? desc.get : () => from[key],
				enumerable: !desc || desc.enumerable
			});
		}
	}
	return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(isNodeMode || !mod || !mod.__esModule || !__hasOwnProp.call(mod, "default") ? __defProp(target, "default", {
	value: mod,
	enumerable: true
}) : target, mod));
var __require = /* @__PURE__ */ ((x) => typeof require !== "undefined" ? require : typeof Proxy !== "undefined" ? new Proxy(x, { get: (a, b) => (typeof require !== "undefined" ? require : a)[b] }) : x)(function(x) {
	if (typeof require !== "undefined") return require.apply(this, arguments);
	throw Error("Calling `require` for \"" + x + "\" in an environment that doesn't expose the `require` function. See https://rolldown.rs/in-depth/bundling-cjs#require-external-modules for more details.");
});
// src/colour.ts
var channels = (hex) => {
	const digits = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex.trim())?.[1];
	if (!digits) return null;
	const full = digits.length === 3 ? [...digits].map((c) => c + c).join("") : digits;
	return [
		0,
		2,
		4
	].map((i) => parseInt(full.slice(i, i + 2), 16));
};
var luminance = (rgb) => {
	const [r, g, b] = rgb.map((value) => {
		const v = value / 255;
		return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
	});
	return .2126 * r + .7152 * g + .0722 * b;
};
/** The WCAG contrast between two colours, from 1 to 21. */
function contrast(a, b) {
	const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
	return (light + .05) / (dark + .05);
}
/** Whether `colour` is legible as small text on `fill`, itself drawn on
white at `opacity`. */
function readableOn(colour, fill, opacity = 1) {
	const text = channels(colour);
	const on = channels(fill)?.map((c) => 255 + (c - 255) * opacity);
	return !text || !on || contrast(text, on) >= 4.5;
}
var INK$3 = "#111827";
/** `colour` for text on the canvas itself, or near-black where it was
chosen to be read on a box. */
var inkOnCanvas = (colour) => colour && channels(colour) && readableOn(colour, "#ffffff") ? colour : INK$3;
/** White or near-black, whichever reads better on `fill`. */
function inkOn(fill) {
	return readableOn("#ffffff", fill) ? "#ffffff" : INK$3;
}
// src/drawing.ts
var prim = (tag, attrs, text) => ({
	tag,
	attrs,
	...text === void 0 ? {} : { text }
});
var group = (attrs, children) => ({
	tag: "g",
	attrs,
	children
});
/** The Studio's font stack; the headless document names the same one. */
var FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif";
/** One line of text. */
function textPrim(content, x, y, size, fill, more = {}) {
	return prim("text", {
		x,
		y,
		fontFamily: FONT,
		fontSize: size,
		...more,
		fill
	}, content);
}
/** SVG attributes that really are camelCase; the rest are hyphenated. */
var CAMEL = /* @__PURE__ */ new Set([
	"clipPathUnits",
	"markerHeight",
	"markerUnits",
	"markerWidth",
	"patternContentUnits",
	"patternTransform",
	"patternUnits",
	"preserveAspectRatio",
	"refX",
	"refY",
	"viewBox"
]);
var attributeName = (name) => name === "className" ? "class" : CAMEL.has(name) ? name : name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
var round = (n) => Math.round(n * 100) / 100;
function escapeXml(text) {
	return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
/** The elements as SVG markup. */
function toMarkup(prims) {
	return prims.map(({ tag, attrs, text, children }) => {
		const written = Object.entries(attrs).filter(([, value]) => value !== void 0).map(([name, value]) => ` ${attributeName(name)}="${escapeXml(String(typeof value === "number" ? round(value) : value))}"`).join("");
		const inner = (text === void 0 ? "" : escapeXml(text)) + toMarkup(children ?? []);
		return inner ? `<${tag}${written}>${inner}</${tag}>` : `<${tag}${written}/>`;
	}).join("");
}
/** Dashes of no length with round ends: dots as wide as the line, one
line's width apart (PP-399). */
var dots = (width) => ({
	strokeDasharray: `0 ${round(width * 2)}`,
	strokeLinecap: "round"
});
/**
* The paint for a Structurizr `border` or line style, scaled to the width
* so a thick dashed line does not read as solid.
*/
function dashPaint(style, width) {
	switch (style?.toLowerCase()) {
		case "dashed": return { strokeDasharray: `${round(width * 5)} ${round(width * 3)}` };
		case "dotted": return dots(width);
		default: return {};
	}
}
/** The same in a legend's swatch, where a dash at its real length would
fill the line and read as solid. */
function swatchDash(style, width) {
	switch (style?.toLowerCase()) {
		case "dashed": return { strokeDasharray: "3 2" };
		case "dotted": return dots(width);
		default: return {};
	}
}
/** A paint as markup, for a line written as text. */
var dashMarkup = ({ strokeDasharray, strokeLinecap }) => (strokeDasharray ? ` stroke-dasharray="${strokeDasharray}"` : "") + (strokeLinecap ? ` stroke-linecap="${strokeLinecap}"` : "");
/** Every platform's own fixed-width font, so one width fits them all. */
var MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace";
/** A fixed-width character per pixel of font size; the widest of those. */
var MONO_WIDTH = .61;
var monoWidth = (text, size) => text.length * size * MONO_WIDTH;
/** `text`, cut to `room` with an ellipsis. */
function fitMono(text, size, room) {
	const letters = Math.floor(room / (size * MONO_WIDTH));
	return text.length <= letters ? text : `${text.slice(0, Math.max(1, letters - 1))}…`;
}
var GAP$1 = 4;
var BOX_PILL = {
	font: 9,
	height: 14,
	pad: 5
};
var LINE_PILL = {
	font: 8,
	height: 11,
	pad: 4
};
var pillWidth = (text, { font, pad }) => monoWidth(text, font) + 2 * pad;
var rowWidth = (pills, size) => pills.reduce((sum, text) => sum + pillWidth(text, size) + GAP$1, -4);
/** The pills to draw: each badge up to two, `FIRST +n` for more or when
they do not fit in `room`. */
function badgePills(badges, size, room = Number.POSITIVE_INFINITY) {
	if (badges.length === 0) return [];
	if (badges.length <= 2 && rowWidth(badges, size) <= room) return [...badges];
	const rest = badges.length > 1 ? ` +${badges.length - 1}` : "";
	const letters = Math.floor((room - 2 * size.pad) / (size.font * MONO_WIDTH)) - rest.length;
	const [first] = badges;
	return [(first.length <= letters ? first : `${first.slice(0, Math.max(1, letters - 1))}…`) + rest];
}
/** The value for a badge: that of the longest prefix it starts with, and
which one that is as written, or the plain value and -1. */
function forBadge(badge, values) {
	if (typeof values !== "object") return [values, -1];
	const prefixes = Object.keys(values).filter(Boolean);
	const found = prefixes.filter((prefix) => badge.toLowerCase().startsWith(prefix.toLowerCase())).sort((a, b) => b.length - a.length)[0];
	return found ? [values[found], prefixes.indexOf(found)] : [values[""], -1];
}
/** How one badge is drawn. An outlined one is white, so it reads the same
on any box, and its text is its colour where that can be read. */
function badgePaint(badge, look = {}) {
	const colour = forBadge(badge, look.badgesColor)[0] ?? "#b3261e";
	const style = forBadge(badge, look.badgesStyle)[0] ?? "solid";
	return style === "solid" ? {
		fill: colour,
		line: colour,
		ink: inkOn(colour),
		dashed: false
	} : {
		fill: "#ffffff",
		line: colour,
		ink: inkOnCanvas(colour),
		dashed: style === "dashed"
	};
}
/** An outlined pill's line, which is inside the size a solid one has. */
var PILL_LINE = 1.2;
function pillPrim(x, y, width, height, badge, look) {
	const { fill, line, dashed } = badgePaint(badge, look);
	const inset = fill === line ? 0 : PILL_LINE / 2;
	return prim("rect", {
		x: x + inset,
		y: y - height / 2 + inset,
		width: width - 2 * inset,
		height: height - 2 * inset,
		rx: height / 2 - inset,
		fill,
		...inset ? {
			stroke: line,
			strokeWidth: PILL_LINE
		} : {},
		...dashed ? { strokeDasharray: "3 2" } : {}
	});
}
/** Badges come in the order their colours do: the plain colour first, then
the prefixes as written (PP-400). Pills in a row from `x`, their middle on `y`, with every badge in full
as the tooltip; and how wide the row is. */
function badgeRow(badges, size, look, room) {
	const sorted = [...badges ?? []].sort((a, b) => forBadge(a, look?.badgesColor)[1] - forBadge(b, look?.badgesColor)[1]);
	const pills = badgePills(sorted, size, room);
	if (pills.length === 0) return {
		width: 0,
		prims: () => []
	};
	return {
		width: rowWidth(pills, size),
		prims: (x, y) => {
			let at = x;
			return [group({ className: "c4-badges" }, [prim("title", {}, sorted.join(", ")), ...pills.flatMap((text, i) => {
				const width = pillWidth(text, size);
				const left = at;
				at += width + GAP$1;
				return [pillPrim(left, y, width, size.height, sorted[i], look), textPrim(text, left + width / 2, y + size.font * .35, size.font, badgePaint(sorted[i], look).ink, {
					fontFamily: MONO,
					fontWeight: 700,
					textAnchor: "middle"
				})];
			})])];
		}
	};
}
var INK$2 = "#111827";
/** Each sign round 0,0, and what it says. */
var STATES = {
	"?": {
		title: "Not yet named",
		d: "M -2.4 -2.1 A 2.4 2.4 0 1 1 0.9 0.1 Q 0 0.6 0 1.7",
		dot: [0, 4]
	},
	hourglass: {
		title: "Interim",
		d: "M -3.2 -4.2 H 3.2 M -3.2 4.2 H 3.2 M -2.4 -4.2 C -2.4 -1.4 2.4 1.4 2.4 4.2 M 2.4 -4.2 C 2.4 -1.4 -2.4 1.4 -2.4 4.2"
	},
	cross: {
		title: "Retiring",
		d: "M -2.8 -2.8 L 2.8 2.8 M 2.8 -2.8 L -2.8 2.8"
	}
};
var CHANGES = {
	"+": {
		title: "Added",
		d: "M -4 0 H 4 M 0 -4 V 4"
	},
	"~": {
		title: "Changed",
		d: "M -4 1 C -3 -2.2 -1.4 -2.2 0 0 S 3 2.2 4 -1"
	},
	"-": {
		title: "Removed",
		d: "M -4 0 H 4"
	}
};
var at = (cx, cy) => ({ transform: `translate(${round(cx)} ${round(cy)})` });
var line = {
	fill: "none",
	strokeLinecap: "round",
	strokeLinejoin: "round"
};
/** The state disc, centred on `cx`,`cy`. */
function stateGlyph(marks, cx, cy) {
	const sign = STATES[marks?.state ?? ""];
	if (!sign) return [];
	return [group({
		className: "c4-glyph",
		...at(cx, cy)
	}, [
		prim("title", {}, sign.title),
		prim("circle", {
			r: 7.5,
			fill: "#ffffff",
			stroke: INK$2,
			strokeWidth: 1
		}),
		prim("path", {
			d: sign.d,
			stroke: INK$2,
			strokeWidth: 1.4,
			...line
		}),
		...sign.dot ? [prim("circle", {
			cx: sign.dot[0],
			cy: sign.dot[1],
			r: .9,
			fill: INK$2
		})] : []
	])];
}
/** The change square, centred on `cx`,`cy`. */
function changeGlyph(marks, cx, cy) {
	const sign = CHANGES[marks?.change ?? ""];
	if (!sign) return [];
	return [group({
		className: "c4-glyph",
		...at(cx, cy)
	}, [
		prim("title", {}, sign.title),
		prim("rect", {
			x: -8,
			y: -8,
			width: 16,
			height: 16,
			rx: 2,
			fill: INK$2
		}),
		prim("path", {
			d: sign.d,
			stroke: "#ffffff",
			strokeWidth: 1.8,
			...line
		})
	])];
}
// src/glyphWidths.ts
var GLYPH_CHARS = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~–—‘’“”…·•×é";
var GLYPH_WIDTHS = {
	"10/400": [
		.293,
		.3228,
		.4893,
		.6416,
		.6416,
		.937,
		.7232,
		.3086,
		.3936,
		.3936,
		.4834,
		.6416,
		.3086,
		.4834,
		.3086,
		.3164,
		.6416,
		.4756,
		.6152,
		.6387,
		.6553,
		.6299,
		.6484,
		.6001,
		.6504,
		.6484,
		.3086,
		.3086,
		.6416,
		.6416,
		.6416,
		.5244,
		.9297,
		.6855,
		.6689,
		.7275,
		.7383,
		.6074,
		.584,
		.7583,
		.7539,
		.2793,
		.5498,
		.6704,
		.5796,
		.8857,
		.7539,
		.7832,
		.647,
		.7832,
		.665,
		.6489,
		.6455,
		.749,
		.6855,
		.9795,
		.6904,
		.667,
		.6734,
		.3936,
		.3164,
		.3936,
		.6416,
		.5571,
		.5117,
		.5635,
		.626,
		.5713,
		.626,
		.583,
		.3736,
		.6211,
		.6001,
		.2588,
		.2583,
		.5547,
		.2646,
		.8818,
		.5952,
		.6025,
		.6221,
		.6211,
		.4021,
		.5257,
		.375,
		.5952,
		.5537,
		.7861,
		.5361,
		.5547,
		.5508,
		.3936,
		.2705,
		.3936,
		.6416,
		.5952,
		.8781,
		.3086,
		.3086,
		.4707,
		.4707,
		.8164,
		.3086,
		.4834,
		.6416,
		.583
	],
	"11/400": [
		.2871,
		.3169,
		.4834,
		.6358,
		.6358,
		.9312,
		.7173,
		.3027,
		.3877,
		.3877,
		.4776,
		.6358,
		.3027,
		.4776,
		.3027,
		.3105,
		.6358,
		.4697,
		.6094,
		.6328,
		.6494,
		.624,
		.6426,
		.5942,
		.6445,
		.6426,
		.3027,
		.3027,
		.6358,
		.6358,
		.6358,
		.5186,
		.9238,
		.6797,
		.6631,
		.7217,
		.7324,
		.6016,
		.5781,
		.7525,
		.748,
		.2734,
		.544,
		.6646,
		.5738,
		.8799,
		.748,
		.7773,
		.6411,
		.7773,
		.6592,
		.6431,
		.6397,
		.7432,
		.6797,
		.9737,
		.6846,
		.6612,
		.6675,
		.3877,
		.3105,
		.3877,
		.6358,
		.5513,
		.5059,
		.5576,
		.6201,
		.5654,
		.6201,
		.5772,
		.3677,
		.6152,
		.5942,
		.2529,
		.2525,
		.5488,
		.2588,
		.876,
		.5894,
		.5967,
		.6162,
		.6152,
		.3963,
		.5198,
		.3691,
		.5894,
		.5479,
		.7803,
		.5303,
		.5488,
		.5449,
		.3877,
		.2647,
		.3877,
		.6358,
		.5894,
		.8761,
		.3027,
		.3027,
		.4648,
		.4648,
		.8105,
		.3027,
		.4776,
		.6358,
		.5772
	],
	"12/600": [
		.2656,
		.3413,
		.5386,
		.6577,
		.6577,
		.999,
		.7334,
		.3306,
		.4131,
		.4131,
		.48,
		.6577,
		.3306,
		.48,
		.3306,
		.3247,
		.6665,
		.4956,
		.6299,
		.6548,
		.6724,
		.6484,
		.668,
		.6118,
		.6753,
		.668,
		.3306,
		.3306,
		.6577,
		.6577,
		.6577,
		.5425,
		.9238,
		.7129,
		.6812,
		.7329,
		.7402,
		.6133,
		.5889,
		.7559,
		.7695,
		.3013,
		.5801,
		.6924,
		.5859,
		.8955,
		.7593,
		.7813,
		.6606,
		.7813,
		.6807,
		.6626,
		.6514,
		.7524,
		.7056,
		.9956,
		.7124,
		.6904,
		.6709,
		.4131,
		.3247,
		.4131,
		.6577,
		.5747,
		.5,
		.5771,
		.6392,
		.5781,
		.6392,
		.5908,
		.3958,
		.6333,
		.6177,
		.2739,
		.2734,
		.582,
		.2808,
		.9116,
		.6128,
		.6099,
		.6348,
		.6348,
		.4233,
		.5427,
		.3992,
		.6128,
		.5693,
		.8228,
		.562,
		.5791,
		.5571,
		.4131,
		.2856,
		.4131,
		.6577,
		.6128,
		.8957,
		.3306,
		.3306,
		.522,
		.522,
		.9043,
		.3306,
		.48,
		.6577,
		.5908
	],
	"13/600": [
		.2598,
		.3355,
		.5327,
		.6519,
		.6519,
		.9932,
		.7276,
		.3247,
		.4072,
		.4072,
		.4741,
		.6519,
		.3247,
		.4741,
		.3247,
		.3189,
		.6607,
		.4898,
		.624,
		.6489,
		.6665,
		.6426,
		.6621,
		.606,
		.6694,
		.6621,
		.3247,
		.3247,
		.6519,
		.6519,
		.6519,
		.5366,
		.918,
		.707,
		.6753,
		.7271,
		.7344,
		.6074,
		.583,
		.75,
		.7637,
		.2954,
		.5742,
		.6865,
		.5801,
		.8897,
		.7534,
		.7754,
		.6548,
		.7754,
		.6748,
		.6568,
		.6455,
		.7466,
		.6997,
		.9898,
		.7066,
		.6846,
		.6651,
		.4072,
		.3189,
		.4072,
		.6519,
		.5689,
		.4941,
		.5713,
		.6333,
		.5723,
		.6333,
		.585,
		.3899,
		.6275,
		.6118,
		.2681,
		.2676,
		.5762,
		.2749,
		.9058,
		.6069,
		.604,
		.6289,
		.6289,
		.4175,
		.5369,
		.3933,
		.6069,
		.5635,
		.8169,
		.5562,
		.5733,
		.5513,
		.4072,
		.2798,
		.4072,
		.6519,
		.6069,
		.8936,
		.3247,
		.3247,
		.5161,
		.5161,
		.8984,
		.3247,
		.4741,
		.6519,
		.585
	],
	"18/600": [
		.2383,
		.315,
		.5095,
		.6318,
		.6318,
		.9683,
		.707,
		.3035,
		.3862,
		.3862,
		.4541,
		.6318,
		.3018,
		.4536,
		.3018,
		.2988,
		.6406,
		.4702,
		.6035,
		.6289,
		.6465,
		.6221,
		.6421,
		.5851,
		.6489,
		.6421,
		.3018,
		.3018,
		.6318,
		.6318,
		.6318,
		.5166,
		.898,
		.6865,
		.6543,
		.707,
		.7139,
		.5864,
		.5625,
		.7295,
		.7427,
		.2749,
		.5537,
		.6655,
		.5591,
		.8691,
		.7329,
		.7554,
		.6338,
		.7554,
		.6538,
		.6362,
		.6245,
		.7261,
		.6792,
		.9692,
		.686,
		.6641,
		.6445,
		.3862,
		.2988,
		.3862,
		.6323,
		.5489,
		.4756,
		.5503,
		.6118,
		.5518,
		.6118,
		.5645,
		.3688,
		.6064,
		.5908,
		.2476,
		.2471,
		.5547,
		.2544,
		.8838,
		.5859,
		.5835,
		.6079,
		.6079,
		.3952,
		.5163,
		.3722,
		.5859,
		.5422,
		.7959,
		.5352,
		.5525,
		.5298,
		.3862,
		.2588,
		.3862,
		.6318,
		.5859,
		.8852,
		.3009,
		.3009,
		.4913,
		.4913,
		.8682,
		.3018,
		.4536,
		.6318,
		.5645
	]
};
/** What an icon beside the text takes from its column: itself and a gap. */
var ICON_BESIDE = 38;
/**
* Character width as a fraction of font size, for a character the glyph
* table does not hold. Erring high keeps text inside the box rather than
* overflowing it.
*/
var CHAR_RATIO = .55;
var BOLD_CHAR_RATIO = .58;
/**
* Headroom when measuring how tall a box must be. The glyph table is one
* machine's font; another platform resolves the stack to a slightly wider
* one, and a line measured as fitting that the browser then wraps is a box
* drawn too short. Only heights pay it — the text itself is broken where
* the browser breaks it.
*/
var MEASURE_MARGIN = 1.02;
var GLYPH_INDEX = new Map([...GLYPH_CHARS].map((ch, i) => [ch, i]));
/** The table for a size and weight, or the nearest size of that weight. */
function glyphTable(fontSize, bold) {
	const weight = bold ? 600 : 400;
	const exact = GLYPH_WIDTHS[`${fontSize}/${weight}`];
	if (exact) return exact;
	let best;
	for (const [key, table] of Object.entries(GLYPH_WIDTHS)) {
		const [size, w] = key.split("/").map(Number);
		if (w !== weight) continue;
		if (!best || Math.abs(size - fontSize) < Math.abs(best[0] - fontSize)) best = [size, table];
	}
	return best?.[1];
}
/**
* How wide `text` draws in the Studio's font, without a DOM (PP-223).
*
* Summed from widths measured in the browser, per size, so the headless
* renderer breaks lines where the canvas does. It used to assume a flat
* 0.55em per character, which runs 8–26% wide.
*/
function measureText(text, fontSize, bold = false) {
	const table = glyphTable(fontSize, bold);
	const fallback = bold ? BOLD_CHAR_RATIO : CHAR_RATIO;
	let em = 0;
	for (const ch of text) {
		const index = GLYPH_INDEX.get(ch);
		em += index !== void 0 && table ? table[index] : fallback;
	}
	return em * fontSize;
}
/**
* Slack added to every measured height.
*
* The leading constants above are whole pixels while the CSS line-heights
* are fractional (13px × 1.25 = 16.25 against a 16px leading, 10px × 1.35
* = 13.5 against 13), so a fully-wrapped box renders a couple of pixels
* taller than the arithmetic here suggests. Being under is the dangerous
* direction — that is an overlap — so the difference is paid back with
* interest and rounded up.
*/
var HEIGHT_SLACK = 10;
/** Extra vertical padding some shapes add on top of `.node`'s own. */
var SHAPE_EXTRA_HEIGHT = {
	Circle: 16,
	Ellipse: 16,
	Cylinder: 18,
	Bucket: 18,
	Folder: 12,
	WebBrowser: 14,
	Window: 14,
	MobileDevicePortrait: 8,
	MobileDeviceLandscape: 8,
	Pill: 8,
	Node: 7
};
/** Horizontal padding some shapes add, which narrows the text column. */
var SHAPE_EXTRA_PAD_X = {
	Circle: 8,
	Ellipse: 8,
	Pipe: 12,
	Hexagon: 22,
	MobileDevicePortrait: 6,
	MobileDeviceLandscape: 8,
	Pill: 9,
	Chevron: 9,
	Parallelogram: 4,
	Card: 3,
	Node: 5
};
/**
* What Structurizr draws without a style (PP-436). A size in a style is in
* proportion to these, as a diagram here is smaller than one of
* Structurizr's: `fontSize 24` and `width 450` ask for what every box has,
* and `fontSize 36` for text half as large again.
*/
var USUAL_FONT_SIZE = 24;
var USUAL_WIDTH = 450;
var USUAL_LINE_WIDTH = 200;
/** How many times the usual size a style's `fontSize` makes the text. */
var textScale = (fontSize) => fontSize ? fontSize / USUAL_FONT_SIZE : 1;
/** The least width and height a style gives a box that grows with its text. */
function leastSize(data) {
	const { width = 0, height = 0 } = data.styleSize ?? {};
	const unit = 200 / USUAL_WIDTH;
	const text = data.fontSize ? 1 : Math.max(1, textScale(data.styleFontSize));
	return {
		width: Math.round(Math.max(200 * text, width * unit)),
		height: Math.round(height * unit)
	};
}
/** The room over or under the text for an icon, or beside it (PP-235). */
var iconTall = (data) => data.icon && data.iconPosition !== "Left" ? 36 : 0;
var iconWide = (data) => data.icon && data.iconPosition === "Left" ? ICON_BESIDE : 0;
/** What an icon at the left takes from the text's column; none when the
text is under the shape, where every icon is in the middle of it. */
var iconRoom = (data) => textBelow(data) ? 0 : iconWide(data);
/** What a glyph in a top corner takes from the name's column, on each side
so the name stays centred (PP-368). */
var GLYPH_ROOM = 9;
/** Where a slanted side pushes the glyph further in. */
var SHAPE_GLYPH_ROOM = {
	Chevron: 14,
	Parallelogram: 14,
	Card: 13,
	Node: 11
};
/** Shapes that have it beside the text instead (`glyphCentre`). */
var GLYPH_AT_SIDE = /* @__PURE__ */ new Set([
	"Circle",
	"Ellipse",
	"Hexagon",
	"Pill"
]);
/** How far in from the text column a node's name is set, at each side. */
function labelInset(data) {
	const shape = data.shape ?? "";
	if (data.notation?.labelPosition === "below") return 0;
	const glyph = data.marks?.glyph && !GLYPH_AT_SIDE.has(shape) ? SHAPE_GLYPH_ROOM[shape] ?? GLYPH_ROOM : 0;
	const fold = shape === "Document" ? data.marks?.proposed ? FOLD_ROOM_RINGED : FOLD_ROOM : 0;
	return Math.max(glyph, fold);
}
/** From the text's column in to clear a document's folded corner. */
var FOLD_ROOM = 5;
var FOLD_ROOM_RINGED = 11;
var ringRoom = (data) => data.marks?.proposed ? 13 : 0;
var idRoom = (data) => data.marks?.labelId ? 12 : 0;
var TAG_SIZE = 9.5;
/**
* The tags by row, in a column `room` wide. One or two share a row, cut to
* fit; a box with protected tags (PP-412) can have more, which take the rows
* they need so that none is cut to nothing.
*/
function tagRows(tags, room) {
	if (!tags?.length) return [];
	if (tags.length <= 2) return [[...tags]];
	const rows = [[]];
	let used = 0;
	for (const tag of tags) {
		const width = Math.min(room, measureText(tag, TAG_SIZE) + 12);
		const row = rows[rows.length - 1];
		if (row.length && used + 4 + width > room) {
			rows.push([tag]);
			used = width;
		} else {
			row.push(tag);
			used += width + (row.length > 1 ? 4 : 0);
		}
	}
	return rows;
}
/** How tall those rows are. */
function tagsHeight(tags, room) {
	const rows = tagRows(tags, room).length;
	return rows && rows * 14 + (rows - 1) * 4;
}
var tagRoom = (data, column) => data.marks?.tags?.length ? 4 + tagsHeight(data.marks.tags, column) : 0;
/** c4studio's own type, as `.node` and its children set it. */
var DEFAULT_TYPOGRAPHY = {
	label: 13,
	labelLeading: 16,
	meta: 10,
	metaLeading: 13,
	description: 10,
	descriptionLeading: 13,
	metaGap: 3,
	descriptionGap: 5
};
/** c4studio's own type, larger or smaller as a style's `fontSize` asks. */
function scaledTypography(scale) {
	if (scale === 1) return DEFAULT_TYPOGRAPHY;
	const label = Math.round(13 * scale * 10) / 10;
	const small = Math.round(10 * scale * 10) / 10;
	return {
		label,
		labelLeading: label * 1.25,
		meta: small,
		metaLeading: small * 1.3,
		description: small,
		descriptionLeading: small * 1.35,
		metaGap: 3 * scale,
		descriptionGap: 5 * scale
	};
}
/**
* The type a node is drawn in (PP-228).
*
* An element Structurizr placed is drawn as `structurizr-diagram.js` draws
* it: the description at `fontSize`, the name at 1.4 times it and the
* metadata at 0.7. Leadings are the CSS line-heights; the gaps grow in
* proportion to c4studio's own at its 10px base.
*/
function nodeTypography(data) {
	const base = data.fontSize;
	if (!base) return scaledTypography(textScale(data.styleFontSize));
	const label = Math.round(base * 14) / 10;
	const meta = Math.round(base * 7) / 10;
	return {
		label,
		labelLeading: label * 1.25,
		meta,
		metaLeading: meta * 1.3,
		description: base,
		descriptionLeading: base * 1.35,
		metaGap: 3 * base / 10,
		descriptionGap: 5 * base / 10
	};
}
/** C4 metadata label per element kind, shown as `[Container: Java]`. */
var KIND_LABELS = {
	person: "Person",
	"person-external": "Person",
	system: "Software System",
	"system-external": "Software System",
	container: "Container",
	component: "Component",
	infrastructure: "Infrastructure Node",
	"container-instance": "Container",
	"system-instance": "Software System",
	group: "Group"
};
/**
* The `[Kind: technology]` line, or null when an element style declares
* `metadata false`. The backend blanks the technology in that case but the
* kind is composed here, so the whole line has to be dropped explicitly.
*/
function metaLine(data) {
	if (data.showMetadata === false) return null;
	if (data.marks?.type) return `[${data.marks.type}]`;
	if (data.kind === "custom") return data.technology ? `[${data.technology}]` : null;
	const kindLabel = KIND_LABELS[data.kind ?? ""] ?? data.kind ?? "";
	if (!kindLabel) return null;
	return data.technology ? `[${kindLabel}: ${data.technology}]` : `[${kindLabel}]`;
}
/**
* The bracketed part of a boundary's label: what it is, and its
* technology when it has one, as `[Deployment Node: Pod]` (PP-260). Empty
* when the style leaves it out.
*/
function boundaryMeta(data) {
	if (data.notation?.boundaryType === false) return "";
	if (data.marks?.type) return data.marks.type;
	const type = data.boundaryLabel ?? data.boundaryType ?? "";
	return data.technology ? `${type}: ${data.technology}` : type;
}
/**
* The narrowest a boundary can be and still hold its label on one line:
* the bold name, then ` [Kind: technology]` in the regular weight, inset
* on both sides. The label never wraps (`white-space: nowrap` on the
* canvas), so a boundary narrower than this lets it run into whatever
* sits beside it (PP-273).
*/
function boundaryLabelWidth(data) {
	const meta = boundaryMeta(data);
	const name = measureText(data.label ?? "", 12, true);
	const type = meta ? measureText(` [${meta}]`, 12) : 0;
	return Math.ceil(name + type + 24);
}
/**
* Split `text` into at most `maxLines` lines that fit `maxWidth`, marking
* a clipped final line with an ellipsis as the CSS line clamp does.
*/
function wrap(text, maxWidth, fontSize, maxLines, bold = false, tail = 0) {
	const fits = (line, after = 0) => measureText(line, fontSize, bold) + after <= maxWidth;
	const clip = (line) => {
		let kept = line;
		while (kept && !fits(`${kept}…`)) kept = kept.slice(0, -1);
		return `${kept.trimEnd()}…`;
	};
	const pieces = [];
	for (const word of text.split(/\s+/).filter(Boolean)) (word.match(/[^-]+-+|[^-]+$|-+/g) ?? [word]).forEach((part, i) => pieces.push({
		text: part,
		glue: i === 0 ? " " : ""
	}));
	const lines = [];
	let current = "";
	for (const [index, piece] of pieces.entries()) {
		const candidate = current ? `${current}${piece.glue}${piece.text}` : piece.text;
		if (fits(candidate, index === pieces.length - 1 ? tail : 0)) {
			current = candidate;
			continue;
		}
		if (current) lines.push(current);
		current = fits(piece.text) ? piece.text : clip(piece.text);
		if (lines.length === maxLines) break;
	}
	if (current && lines.length < maxLines) lines.push(current);
	if (lines.length > maxLines) lines.length = maxLines;
	const visible = (line) => line.replace(/\s+/g, "");
	if (visible(lines.join("")).replace(/…$/, "").length < visible(text).length && lines.length) {
		const last = lines[lines.length - 1];
		if (!last.endsWith("…")) lines[lines.length - 1] = clip(last);
	}
	return lines;
}
/** Whether a node renders as the C4 person silhouette. */
function isPersonNode(data) {
	return data.shape === "Person" || data.shape === "Robot" || data.shape === void 0 && (data.kind ?? "").startsWith("person");
}
/** The least column that text gets: a shape may be far narrower. */
var UNDER_WIDTH = 140;
/** A shape with its text under it, when no style sizes it. */
var UNDER_SIZE = {
	width: 72,
	height: 48
};
/** Shapes that keep the size a style gives them, and how much of each side
is inside the rectangle their text can use. */
var INSCRIBED = {
	Circle: .7,
	Ellipse: .7,
	Diamond: .5
};
/** A gateway's, when no style sizes it: too small for most names, which go
under it. */
var DIAMOND_SIZE = 56;
/** The size a style gives a shape that keeps it; one side alone is both. */
function styledSize(data) {
	const { width, height } = data.styleSize ?? {};
	const either = width ?? height ?? (data.shape === "Diamond" ? DIAMOND_SIZE : void 0);
	return either && INSCRIBED[data.shape ?? ""] ? {
		width: width ?? either,
		height: height ?? either
	} : void 0;
}
/** Whether a node's text is under its shape: where a style puts it, and
where a shape of a given size has no room for it. */
function textBelow(data) {
	const wanted = data.notation?.labelPosition;
	if (wanted) return wanted === "below";
	const size = styledSize(data);
	if (!size) return false;
	const share = INSCRIBED[data.shape ?? ""];
	const column = size.width * share - iconWide(data);
	return Object.values(nodeTextLines(data, column)).flat().some((line) => line.endsWith("…")) || textHeight(data, column) > size.height * share;
}
/** The size a node's shape has whatever its text; undefined for a box that
grows with it. */
function shapeSize(data) {
	if (!textBelow(data)) return styledSize(data);
	const { width, height } = data.styleSize ?? {};
	const round = INSCRIBED[data.shape ?? ""] !== void 0;
	const usual = data.shape === "Diamond" ? DIAMOND_SIZE : UNDER_SIZE.height;
	const either = round ? width ?? height ?? usual : void 0;
	return {
		width: width ?? either ?? UNDER_SIZE.width,
		height: height ?? either ?? UNDER_SIZE.height
	};
}
/** How big an icon is in a shape with its text under it. */
var underIcon = (shape) => Math.min(30, Math.min(shape.width, shape.height) * .6);
/** Where a node's shape is drawn: the whole node, less what rises above it
and any text under it. Made larger by hand, the shape grows. */
function shapeBox(data, node) {
	const { above } = nodeInsets(data);
	const y = node.y + above;
	const size = shapeSize(data);
	if (!size || !textBelow(data)) return {
		x: node.x,
		y,
		width: node.width,
		height: node.height - above
	};
	const room = node.height - above - 6 - textHeight(data, node.width, false);
	const scale = room > size.height + 2 ? Math.max(1, Math.min(room / size.height, node.width / size.width)) : 1;
	const [width, height] = [size.width * scale, size.height * scale];
	return {
		x: node.x + (node.width - width) / 2,
		y,
		width,
		height
	};
}
var GROWING = /* @__PURE__ */ new Set(["Pill"]);
/**
* How wide a node is drawn when nobody has sized it: every box the same,
* but for a shape that grows to keep its name on one line (PP-369).
*/
function nodeWidth(data) {
	const size = shapeSize(data);
	if (size) return textBelow(data) ? Math.max(size.width, UNDER_WIDTH) : size.width;
	const least = leastSize(data).width;
	if (!GROWING.has(data.shape ?? "")) return least;
	const beside = 200 - textWidth(data, 200);
	const name = measureText(data.label ?? "", nodeTypography(data).label, true) * MEASURE_MARGIN + ringRoom(data);
	return Math.max(least, Math.min(320, Math.ceil(name + beside)));
}
/** Width of the text column inside a node of the given shape: `.node`'s
width less its padding and border, as `box-sizing: border-box` has it. */
function textWidth(data, width = nodeWidth(data)) {
	if (textBelow(data)) return width;
	if (styledSize(data)) return width * INSCRIBED[data.shape ?? ""] - iconWide(data);
	return width - 2 * (13 + (SHAPE_EXTRA_PAD_X[data.shape ?? ""] ?? 0)) - iconWide(data);
}
/** The wrapped lines a node will show, each already capped and ellipsised,
in a column `inner` wide. */
function nodeTextLines(data, inner = textWidth(data)) {
	const meta = metaLine(data);
	const type = nodeTypography(data);
	return {
		label: wrap(data.label ?? "", inner - 2 * labelInset(data), type.label, 4, true, ringRoom(data)),
		meta: meta ? wrap(meta, inner, type.meta, 2) : [],
		description: data.description ? wrap(data.description, inner, type.description, 4) : []
	};
}
/**
* How tall a node's own text is, in a box `width` wide: the least a box can
* be resized to (PP-224) without clipping it.
*/
function nodeContentHeight(data, width = nodeWidth(data)) {
	const person = isPersonNode(data);
	if (shapeSize(data)) {
		const { height, bodyTop } = nodeDrawnBox(data, width);
		return Math.ceil(height - (person ? bodyTop : 0));
	}
	const lines = nodeTextLines(data, textWidth(data, width) / MEASURE_MARGIN);
	const type = nodeTypography(data);
	let height = iconTall(data);
	height += lines.label.length * type.labelLeading;
	if (lines.meta.length) height += type.metaGap + lines.meta.length * type.metaLeading;
	if (lines.description.length) height += type.descriptionGap + lines.description.length * type.descriptionLeading;
	height += tagRoom(data, textWidth(data, width)) + idRoom(data);
	if (iconWide(data)) height = Math.max(height, 30);
	height += (person ? 20 : 10) + 10;
	height += SHAPE_EXTRA_HEIGHT[data.shape ?? ""] ?? 0;
	height += HEIGHT_SLACK;
	return Math.ceil(height);
}
/**
* What `index.css` gives `.node` per shape, beyond its 10px padding and
* 1px border: the room above the box that a cap, tab or title bar is
* drawn in, and the padding and border that differ.
*/
var SHAPE_CSS = {
	Cylinder: {
		above: 12,
		padTop: 16
	},
	Bucket: {
		above: 12,
		padTop: 16
	},
	Folder: { above: 12 },
	WebBrowser: { above: 14 },
	Window: { above: 14 },
	Circle: {
		padTop: 18,
		padBottom: 18,
		minHeight: 130
	},
	Ellipse: {
		padTop: 18,
		padBottom: 18,
		minHeight: 130
	},
	Hexagon: { border: 0 },
	MobileDevicePortrait: {
		padTop: 14,
		padBottom: 14
	},
	MobileDeviceLandscape: { border: 7 },
	Pill: {
		padTop: 14,
		padBottom: 14
	},
	Node: { padTop: 17 }
};
/** The room around a node's text: its border, its padding above and below,
what is drawn above the box, and the least height its shape takes. */
function nodeInsets(data) {
	const person = isPersonNode(data);
	const css = !person && SHAPE_CSS[data.shape ?? ""] || {};
	const outlined = data.border || data.stroke || data.strokeWidth !== void 0;
	const above = person ? 22 : css.above ?? 0;
	const size = shapeSize(data);
	if (size) {
		const below = textBelow(data);
		return {
			border: 0,
			padTop: below ? size.height + 6 : 0,
			padBottom: 0,
			above,
			minHeight: below ? 0 : insideHeight(data, size, size.width)
		};
	}
	const border = outlined ? data.strokeWidth ?? 1 : css.border ?? 1;
	const padTop = person ? 20 : css.padTop ?? 10;
	const padBottom = css.padBottom ?? 10;
	return {
		border,
		padTop,
		padBottom,
		above,
		minHeight: Math.max(css.minHeight ?? 0, leastSize(data).height - above, iconWide(data) ? 2 * border + padTop + padBottom + 30 : 0)
	};
}
/** How tall a node's lines of text are, at the CSS line-heights, which the
leadings above round to whole pixels. */
function textHeight(data, column, icon = true) {
	const lines = nodeTextLines(data, column);
	const type = nodeTypography(data);
	let text = icon ? iconTall(data) : 0;
	text += lines.label.length * type.label * 1.25;
	if (lines.meta.length) text += type.metaGap + lines.meta.length * type.meta * 1.3;
	if (lines.description.length) text += type.descriptionGap + lines.description.length * type.description * 1.35;
	return text + tagRoom(data, column) + idRoom(data);
}
/** A sized shape told to keep its text grows taller only when it must. */
var insideHeight = (data, size, width) => Math.max(size.height, Math.max(textHeight(data, textWidth(data, width)), iconWide(data) && 30) / INSCRIBED[data.shape ?? ""]);
/**
* The node exactly as the Studio's CSS draws it, for an element with no
* size of its own (PP-257).
*
* `nodeHeight` is the slot dagre reserves, with a floor and some slack so
* text can never overlap the rank below; the Studio draws a box only as
* tall as its text, at the top of that slot. This is that box, worked out
* the way the browser lays it out: `border-box` sizing, each field's lines
* at its CSS line-height, the shape's own padding, border and margin. So
* `c4 render` draws what the Studio shows, and lines end where they do
* there.
*/
function nodeDrawnBox(data, width = nodeWidth(data)) {
	const { border, padTop, padBottom, above, minHeight } = nodeInsets(data);
	const size = shapeSize(data);
	const below = textBelow(data);
	const text = textHeight(data, textWidth(data, width), !below);
	if (size && below) {
		const textTop = size.height + 6;
		return {
			height: above + textTop + text,
			bodyTop: above,
			textTop
		};
	}
	if (size) {
		const box = insideHeight(data, size, width);
		return {
			height: box,
			bodyTop: 0,
			textTop: (box - text) / 2
		};
	}
	const natural = 2 * border + padTop + padBottom + text;
	const box = Math.max(natural, minHeight);
	const textTop = border + padTop + (box - natural) / 2;
	return {
		height: above + box,
		bodyTop: above,
		textTop
	};
}
/**
* How tall a node must be to show its text without clipping it.
*
* Never smaller than the kind's floor, so short-labelled nodes keep the
* proportions the diagram is used to; taller whenever the content needs
* it, which is the whole point.
*/
function nodeHeight(data, width = nodeWidth(data)) {
	const floor = (isPersonNode(data) ? 150 : 110) + iconTall(data);
	return Math.max(floor, leastSize(data).height, nodeContentHeight(data, width));
}
/** The full box a node occupies in the layout. */
function nodeBox(data) {
	const width = nodeWidth(data);
	if (shapeSize(data)) return {
		width,
		height: Math.ceil(nodeDrawnBox(data, width).height)
	};
	return {
		width,
		height: nodeHeight(data)
	};
}
/**
* The plate an edge label draws as: wrapped as the canvas wraps it, plus
* padding. `c4 render` paints exactly this box, and the ELK layout engine
* reserves it between ranks so labels have somewhere to go (PP-277).
*/
function edgeLabelBox(text, { size, leading, maxWidth }) {
	const lines = wrap(text, maxWidth - 12, size, Number.POSITIVE_INFINITY);
	return {
		lines,
		width: Math.max(...lines.map((line) => measureText(line, size))) + 12,
		height: lines.length * leading + 4
	};
}
/**
* The same, as a relationship style's `fontSize` and `width` have it (PP-436).
* The leading is never less than the usual, which badges beside the text fit.
*/
function edgeLabelType(data) {
	if (!data.styleFontSize && !data.styleWidth) return {
		size: 10,
		leading: 12,
		maxWidth: 160
	};
	const scale = textScale(data.styleFontSize);
	const size = Math.round(10 * scale * 10) / 10;
	const words = (data.label ?? "").split(/\s+/).map((word) => measureText(word, size));
	return {
		size,
		leading: Math.max(12, Math.round(12 * scale)),
		maxWidth: Math.max(Math.round(160 * (data.styleWidth ?? USUAL_LINE_WIDTH) / USUAL_LINE_WIDTH), Math.ceil(Math.max(...words) * MEASURE_MARGIN) + 12)
	};
}
// src/outlines.ts
var r = round;
/** How far a circle's edge has moved in, `along` from where it starts. */
var arc = (radius, along) => along >= radius ? 0 : radius - Math.sqrt(Math.max(0, radius ** 2 - (radius - along) ** 2));
var pill = {
	path({ x, y, width, height }) {
		const radius = Math.min(height, width) / 2;
		const turn = `A ${r(radius)} ${r(radius)} 0 0 1`;
		return `M ${r(x + radius)} ${r(y)} L ${r(x + width - radius)} ${r(y)} ${turn} ${r(x + width - radius)} ${r(y + height)} L ${r(x + radius)} ${r(y + height)} ${turn} ${r(x + radius)} ${r(y)} Z`;
	},
	gap(side, at, { width, height }) {
		return arc(Math.min(height, width) / 2, Math.min(at, (side === "left" || side === "right" ? height : width) - at));
	},
	top: ({ width, height }) => {
		const radius = Math.min(height, width) / 2;
		return {
			left: radius,
			right: radius
		};
	},
	glyph: ({ height }, half) => ({
		left: half + 4,
		right: half + 4,
		dy: height / 2
	}),
	controls: {
		left: 14,
		right: 14
	},
	swatch: .6
};
/** A closed path through `points`. */
var polygon = (points) => `M ${points.map(([px, py]) => `${r(px)} ${r(py)}`).join(" L ")} Z`;
/** How far a chevron's point sticks out, and its notch goes in. */
var NOTCH = 16;
var chevron = {
	path({ x, y, width, height }, scale = 1) {
		const [notch, middle] = [NOTCH * scale, y + height / 2];
		return polygon([
			[x, y],
			[x + width - notch, y],
			[x + width, middle],
			[x + width - notch, y + height],
			[x, y + height],
			[x + notch, middle]
		]);
	},
	gap(side, at, { width, height }) {
		const fromMiddle = Math.min(1, Math.abs(at - height / 2) / (height / 2));
		if (side === "left") return NOTCH * (1 - fromMiddle);
		if (side === "right") return NOTCH * fromMiddle;
		return Math.max(0, (at - (width - NOTCH)) / NOTCH) * (height / 2);
	},
	top: () => ({
		left: 8,
		right: NOTCH
	}),
	glyph: ({ height }, half) => ({
		left: 3 + half + NOTCH * (3 + 2 * half) / (height / 2),
		right: 2 + half + NOTCH * (1 - 3 / (height / 2)),
		dy: half + 3
	}),
	controls: {
		left: 6,
		right: 14
	},
	swatch: .7
};
/** A document's rounded corners, and its folded one. */
var PAGE_RADIUS = 10;
var FOLD = 16;
var document = {
	path({ x, y, width, height }, scale = 1) {
		const [radius, fold] = [PAGE_RADIUS * scale, FOLD * scale];
		const turn = `A ${r(radius)} ${r(radius)} 0 0 1`;
		const [right, bottom] = [x + width, y + height];
		return `M ${r(x + radius)} ${r(y)} L ${r(right - fold)} ${r(y)} L ${r(right)} ${r(y + fold)} L ${r(right)} ${r(bottom - radius)} ${turn} ${r(right - radius)} ${r(bottom)} L ${r(x + radius)} ${r(bottom)} ${turn} ${r(x)} ${r(bottom - radius)} L ${r(x)} ${r(y + radius)} ${turn} ${r(x + radius)} ${r(y)} Z`;
	},
	lines({ x, y, width }, scale = 1) {
		const [from, fold] = [x + width - FOLD * scale, FOLD * scale];
		return `M ${r(from)} ${r(y)} L ${r(from)} ${r(y + fold)} L ${r(x + width)} ${r(y + fold)}`;
	},
	gap(side, at, { width, height }) {
		if (side === "top" && at > width - FOLD) return at - (width - FOLD);
		if (side === "right" && at < FOLD) return FOLD - at;
		return arc(PAGE_RADIUS, Math.min(at, (side === "left" || side === "right" ? height : width) - at));
	},
	top: () => ({
		left: PAGE_RADIUS,
		right: FOLD
	}),
	glyph: (_box, half) => ({
		left: half + 3,
		right: half + 3,
		dy: half + 3,
		dyRight: FOLD + half + 2
	}),
	controls: {
		left: 0,
		right: 12
	},
	swatch: .95
};
/** How far a parallelogram's top edge leans over its bottom one. */
var SKEW = 12;
var parallelogram = {
	path({ x, y, width, height }, scale = 1) {
		const skew = SKEW * scale;
		return polygon([
			[x + skew, y],
			[x + width, y],
			[x + width - skew, y + height],
			[x, y + height]
		]);
	},
	gap(side, at, { width, height }) {
		if (side === "left") return SKEW * (1 - at / height);
		if (side === "right") return SKEW * at / height;
		const over = side === "top" ? SKEW - at : at - (width - SKEW);
		return Math.max(0, over) / SKEW * height;
	},
	top: () => ({
		left: SKEW,
		right: 8
	}),
	glyph: ({ height }, half) => ({
		left: 2 + half + SKEW * (1 - 3 / height),
		right: 3 + half + SKEW * (3 + 2 * half) / height,
		dy: half + 3
	}),
	controls: {
		left: 10,
		right: 8
	},
	swatch: .7
};
/** A card's corners, and how far in its rule is. */
var CARD_RADIUS = 2;
var RULE = 7;
var OUTLINES = {
	Card: {
		path({ x, y, width, height }) {
			const radius = CARD_RADIUS;
			const turn = `A ${radius} ${radius} 0 0 1`;
			const [right, bottom] = [x + width, y + height];
			return `M ${r(x + radius)} ${r(y)} L ${r(right - radius)} ${r(y)} ${turn} ${r(right)} ${r(y + radius)} L ${r(right)} ${r(bottom - radius)} ${turn} ${r(right - radius)} ${r(bottom)} L ${r(x + radius)} ${r(bottom)} ${turn} ${r(x)} ${r(bottom - radius)} L ${r(x)} ${r(y + radius)} ${turn} ${r(x + radius)} ${r(y)} Z`;
		},
		lines({ x, y, height }, scale = 1) {
			const at = x + Math.max(3.5, RULE * scale);
			return `M ${r(at)} ${r(y)} L ${r(at)} ${r(y + height)}`;
		},
		gap(side, at, { width, height }) {
			return arc(CARD_RADIUS, Math.min(at, (side === "left" || side === "right" ? height : width) - at));
		},
		top: () => ({
			left: RULE,
			right: 8
		}),
		glyph: (_box, half) => ({
			left: 10 + half,
			right: half + 3,
			dy: half + 3
		}),
		controls: {
			left: RULE,
			right: 0
		},
		swatch: .8
	},
	Chevron: chevron,
	Diamond: {
		path: ({ x, y, width, height }) => polygon([
			[x + width / 2, y],
			[x + width, y + height / 2],
			[x + width / 2, y + height],
			[x, y + height / 2]
		]),
		gap(side, at, { width, height }) {
			const [along, across] = side === "left" || side === "right" ? [height, width] : [width, height];
			return across / 2 * Math.min(1, Math.abs(at - along / 2) / (along / 2));
		},
		top: ({ width }) => ({
			left: width / 2,
			right: width / 2
		}),
		glyph: ({ width, height }, half) => {
			const inset = half / Math.sin(Math.atan2(height, width)) + 4;
			return {
				left: inset,
				right: inset,
				dy: height / 2
			};
		},
		controls: {
			left: 0,
			right: 0
		},
		swatch: 1
	},
	Document: document,
	Node: {
		path({ x, y, width, height }, scale = 1) {
			const deep = 7 * scale;
			const [right, bottom] = [x + width, y + height];
			return polygon([
				[x, y + deep],
				[x + deep, y],
				[right, y],
				[right, bottom - deep],
				[right - deep, bottom],
				[x, bottom]
			]);
		},
		shades({ x, y, width, height }, scale = 1) {
			const deep = 7 * scale;
			const [right, bottom] = [x + width, y + height];
			const top = polygon([
				[x, y + deep],
				[x + deep, y],
				[right, y],
				[right - deep, y + deep]
			]);
			const side = polygon([
				[right - deep, y + deep],
				[right, y],
				[right, bottom - deep],
				[right - deep, bottom]
			]);
			return [{
				d: top,
				opacity: .06
			}, {
				d: side,
				opacity: .16
			}];
		},
		lines({ x, y, width, height }, scale = 1) {
			const deep = 7 * scale;
			const [edge, front] = [r(x + width - deep), r(y + deep)];
			return `M ${r(x)} ${front} L ${edge} ${front} L ${edge} ${r(y + height)} M ${edge} ${front} L ${r(x + width)} ${r(y)}`;
		},
		gap(side, at, { width, height }) {
			if (side === "left" || side === "top") return Math.max(0, 7 - at);
			return Math.max(0, at - ((side === "right" ? height : width) - 7));
		},
		top: () => ({
			left: 8,
			right: 8
		}),
		glyph: (_box, half) => ({
			left: half + 3,
			right: 7 + half + 3,
			dy: 7 + half + 3
		}),
		controls: {
			left: 0,
			right: 7,
			top: 7
		},
		swatch: .9,
		swatchScale: .45
	},
	Parallelogram: parallelogram,
	Pill: pill
};
/** The drawing for one of these shapes; undefined for Structurizr's own. */
var outlineOf = (shape) => OUTLINES[shape ?? ""];
/** How far an ellipse's edge is inside its box. */
var roundGap = (side, at, { width, height }) => {
	const [along, across] = side === "left" || side === "right" ? [height, width] : [width, height];
	const off = Math.min(1, Math.abs(at - along / 2) / (along / 2));
	return across / 2 * (1 - Math.sqrt(1 - off * off));
};
var isRound = (shape) => shape === "Circle" || shape === "Ellipse";
/** `box` as a line's end sees it: with its outline, where that is not the
box itself. */
function endRect(box, shape) {
	const gap = isRound(shape) ? roundGap : outlineOf(shape)?.gap;
	return gap ? {
		...box,
		gap
	} : box;
}
/** The same for an element: its shape alone, when its text is under it. */
function nodeEnd(box, data) {
	if (!textBelow(data)) return endRect(box, data.shape);
	const shape = shapeBox(data, box);
	const height = shape.y + shape.height - box.y;
	const below = {
		width: box.width,
		height: box.height - height
	};
	return endRect({
		...box,
		x: shape.x,
		width: shape.width,
		height,
		below
	}, data.shape);
}
// src/hatch.ts
var HATCH_ID = "c4-hatch";
var SPACING = 7;
var INK$1 = "#111827";
var INK_OPACITY = .4;
/** The pattern, for a drawing's `<defs>`. */
var hatchPattern = () => ({
	tag: "pattern",
	attrs: {
		id: HATCH_ID,
		width: SPACING,
		height: SPACING,
		patternUnits: "userSpaceOnUse",
		patternTransform: "rotate(45)"
	},
	children: [prim("path", {
		d: `M ${SPACING / 2} 0 V ${SPACING}`,
		stroke: INK$1,
		strokeOpacity: INK_OPACITY,
		strokeWidth: 1
	})]
});
/** A fill that uses the pattern. */
var HATCH_FILL = `url(#${HATCH_ID})`;
var isHatched = (data) => data.notation?.fillPattern === "hatch";
/**
* `prims` with the lines laid over every part filled with `fill`, and that
* part's outline over the lines. Each part is its own shape, so nothing
* needs clipping.
*/
var hatched = (prims, fill) => prims.flatMap((part) => part.attrs.fill === fill ? [{
	...part,
	attrs: {
		...part.attrs,
		stroke: "none"
	}
}, {
	...part,
	attrs: {
		...part.attrs,
		fill: HATCH_FILL,
		fillOpacity: void 0
	}
}] : [part]);
// src/shapes.ts
var NODE_RADIUS = 8;
var PERSON_RADIUS = 18;
/** An unstyled box's faint outline. */
var NODE_STROKE = "rgba(0,0,0,0.12)";
var fillPaint = (data, fill) => ({
	fill,
	fillOpacity: data.notation?.fillOpacity
});
/** Fill and outline attributes for a node, honouring its element style. */
function paintOf$1(data, fill) {
	const width = data.strokeWidth ?? 1;
	return {
		...fillPaint(data, fill),
		stroke: data.stroke || "rgba(0,0,0,0.12)",
		strokeWidth: width,
		...dashPaint(data.border, width)
	};
}
/** A rectangle with its own radius at each corner, clockwise from the
top left, as CSS's `border-radius` takes them; `[rx, ry]` per corner. */
function roundedRect(x, y, width, height, [tl, tr, br, bl]) {
	const r = round;
	return `M ${r(x + tl[0])} ${r(y)} L ${r(x + width - tr[0])} ${r(y)} A ${r(tr[0])} ${r(tr[1])} 0 0 1 ${r(x + width)} ${r(y + tr[1])} L ${r(x + width)} ${r(y + height - br[1])} A ${r(br[0])} ${r(br[1])} 0 0 1 ${r(x + width - br[0])} ${r(y + height)} L ${r(x + bl[0])} ${r(y + height)} A ${r(bl[0])} ${r(bl[1])} 0 0 1 ${r(x)} ${r(y + height - bl[1])} L ${r(x)} ${r(y + tl[1])} A ${r(tl[0])} ${r(tl[1])} 0 0 1 ${r(x + tl[0])} ${r(y)} Z`;
}
var corners = (rx, ry) => Array(4).fill([rx, ry]);
/** An outline's darker faces, over its fill. */
var shadePrims = (own, box, scale) => (own.shades?.(box, scale) ?? []).map(({ d, opacity }) => prim("path", {
	d,
	fill: "#000000",
	fillOpacity: opacity
}));
/** `.node--mobile-*`'s thick sides, 7px of translucent black. */
var DEVICE_FRAME = 7;
/** How far a window's title bar rises above its box. */
var TITLE_BAR = 13;
/**
* The box outline, drawn as the Studio's CSS draws each shape. `box` is the
* box itself; a cap, tab or title bar goes in the room above it. The
* pseudo-elements that draw those are `content-box` (the global
* `border-box` rule does not reach `::before`), so their 1px borders add to
* the heights the CSS gives them.
*/
function shapePrims(data, box, fill) {
	const { x, y, width, height } = box;
	const paint = paintOf$1(data, fill);
	const outlined = Boolean(data.border || data.stroke || data.strokeWidth !== void 0);
	const path = (d, attrs = paint) => prim("path", {
		d,
		...attrs
	});
	const rect = (radius) => prim("rect", {
		x,
		y,
		width,
		height,
		...radius,
		...paint
	});
	const own = outlineOf(data.shape);
	if (own) {
		const lines = own.lines?.(box);
		return [
			path(own.path(box)),
			...shadePrims(own, box),
			...lines ? [path(lines, {
				...paint,
				fill: "none"
			})] : []
		];
	}
	switch (data.shape) {
		case "Circle":
		case "Ellipse": return [prim("ellipse", {
			cx: x + width / 2,
			cy: y + height / 2,
			rx: width / 2,
			ry: height / 2,
			...paint
		})];
		case "Hexagon": {
			const inset = width * .25;
			return [prim("polygon", {
				points: [
					[x + inset, y],
					[x + width - inset, y],
					[x + width, y + height / 2],
					[x + width - inset, y + height],
					[x + inset, y + height],
					[x, y + height / 2]
				].map(([px, py]) => `${round(px)},${round(py)}`).join(" "),
				...outlined ? paint : fillPaint(data, fill)
			})];
		}
		case "Cylinder":
		case "Bucket": {
			const rx = Math.min(55, width / 2);
			return [path(roundedRect(x, y, width, height, [
				[0, 0],
				[0, 0],
				[rx, 14],
				[rx, 14]
			])), prim("ellipse", {
				cx: x + width / 2,
				cy: y + 2,
				rx: width / 2,
				ry: 13,
				...paint
			})];
		}
		case "Pipe": return [rect({
			rx: 18,
			ry: height / 2
		})];
		case "Folder": {
			const tabWidth = .42 * (width - 2) + 2;
			const tab = `M ${round(x)} ${round(y + 3)} L ${round(x)} ${round(y - 4)} A 6 6 0 0 1 ${round(x + 6)} ${round(y - 10)} L ${round(x + tabWidth - 6)} ${round(y - 10)} A 6 6 0 0 1 ${round(x + tabWidth)} ${round(y - 4)} L ${round(x + tabWidth)} ${round(y + 3)}`;
			return [
				path(roundedRect(x, y, width, height, [
					[0, 0],
					[6, 6],
					[6, 6],
					[6, 6]
				])),
				path(`${tab} Z`, fillPaint(data, fill)),
				path(tab, {
					...paint,
					fill: "none"
				})
			];
		}
		case "WebBrowser":
		case "Window": {
			const top = y - TITLE_BAR;
			const line = data.strokeWidth ?? 1;
			const middle = y - TITLE_BAR / 2;
			const window = roundedRect(x, top, width, height + TITLE_BAR, corners(6, 6));
			const bar = roundedRect(x, top, width, TITLE_BAR, [
				[6, 6],
				[6, 6],
				[0, 0],
				[0, 0]
			]);
			const light = {
				fill: "#ffffff",
				fillOpacity: .85
			};
			const first = x + 9;
			const address = first + 21;
			return [
				path(window, fillPaint(data, fill)),
				path(bar, {
					fill: "#000000",
					fillOpacity: .22
				}),
				...[
					0,
					6,
					12
				].map((dx) => prim("circle", {
					cx: round(first + dx),
					cy: middle,
					r: 1.75,
					...light
				})),
				...data.shape === "WebBrowser" ? [prim("rect", {
					x: round(address),
					y: middle - 3,
					width: round(x + width - 9 - address),
					height: 6,
					rx: 3,
					ry: 3,
					...light
				})] : [],
				path(`M ${round(x)} ${round(y)} H ${round(x + width)}`, {
					stroke: data.stroke || "rgba(0,0,0,0.12)",
					strokeWidth: Math.min(line, 1.5)
				}),
				path(window, {
					...paint,
					fill: "none",
					fillOpacity: void 0
				})
			];
		}
		case "MobileDevicePortrait":
		case "MobileDeviceLandscape": {
			const outer = rect({
				rx: 16,
				ry: 16
			});
			if (outlined) return [outer];
			const [sx, sy] = data.shape === "MobileDevicePortrait" ? [DEVICE_FRAME, 1] : [1, DEVICE_FRAME];
			const inner = roundedRect(x + sx, y + sy, width - 2 * sx, height - 2 * sy, corners(16 - sx, 16 - sy));
			return [outer, path(`${roundedRect(x, y, width, height, corners(16, 16))} ${inner}`, {
				fill: "#000000",
				fillOpacity: "0.28",
				fillRule: "evenodd"
			})];
		}
		case "Box": return [rect()];
		default: {
			const radius = isPersonNode(data) ? PERSON_RADIUS : NODE_RADIUS;
			return [rect({
				rx: radius,
				ry: radius
			})];
		}
	}
}
/**
* Where a shape's top edge meets its corners: how far in from the side, and
* how far below the box's top (`drop`). What sits on the outline goes there, so it
* touches the shape rather than the rectangle round it.
*/
function topCorner(data, box) {
	const own = outlineOf(data.shape);
	if (own) return {
		...own.top(box),
		drop: 0,
		centred: data.shape === "Diamond"
	};
	const { inset, ...rest } = evenCorner(data, box);
	return {
		left: inset,
		right: inset,
		...rest
	};
}
/** The same, for the shapes that are the same on both sides. */
function evenCorner(data, { width }) {
	switch (data.shape) {
		case "Circle":
		case "Ellipse": return {
			inset: 0,
			drop: 2,
			centred: true
		};
		case "Hexagon": return {
			inset: width * .25,
			drop: 0
		};
		case "Cylinder":
		case "Bucket": {
			const inset = 16;
			const across = 1 - inset / (width / 2);
			return {
				inset,
				drop: 2 - 13 * Math.sqrt(Math.max(0, 1 - across * across))
			};
		}
		case "WebBrowser":
		case "Window": return {
			inset: 8,
			drop: -13
		};
		case "Pipe": return {
			inset: 18,
			drop: 0
		};
		default: return {
			inset: isPersonNode(data) ? PERSON_RADIUS : NODE_RADIUS,
			drop: 0
		};
	}
}
/**
* Where a glyph's centre goes, from each side of the box, for the whole
* glyph (`half` its size) to sit inside the outline. A shape with no
* corners to speak of has it halfway down, in its side point.
*/
function glyphCentre(data, box, half) {
	const own = outlineOf(data.shape);
	if (own) return own.glyph(box, half);
	const { dx, dy } = evenGlyph(data, box, half);
	return {
		left: dx,
		right: dx,
		dy
	};
}
function evenGlyph(data, box, half) {
	const near = half + 3;
	const { width, height } = box;
	switch (data.shape) {
		case "Circle":
		case "Ellipse": return {
			dx: near + 1,
			dy: height / 2
		};
		case "Hexagon": {
			const slope = Math.atan2(height / 2, width * .25);
			return {
				dx: half / Math.sin(slope) + 6,
				dy: height / 2
			};
		}
		case "Pipe": {
			const above = 1 - (near - half) / (height / 2);
			return {
				dx: 18 * (1 - Math.sqrt(Math.max(0, 1 - above * above))) + half,
				dy: near
			};
		}
		case "Cylinder":
		case "Bucket": return {
			dx: near,
			dy: 15 + half
		};
		case "WebBrowser":
		case "Window": return {
			dx: near,
			dy: near + 1
		};
		case "MobileDevicePortrait":
		case "MobileDeviceLandscape": return {
			dx: near + DEVICE_FRAME,
			dy: near + DEVICE_FRAME
		};
		default: return isPersonNode(data) ? {
			dx: near + 3,
			dy: near + 2
		} : {
			dx: near,
			dy: near
		};
	}
}
/** The whole node: a person's head behind the box, then the box. `box` is
the box alone, below the head. */
function nodeShapePrims(data, box, fill) {
	const prims = plainShapePrims(data, box, fill);
	return isHatched(data) ? hatched(prims, fill) : prims;
}
function plainShapePrims(data, box, fill) {
	const body = shapePrims(data, box, fill);
	if (!isPersonNode(data)) return body;
	return [prim("circle", {
		cx: box.x + box.width / 2,
		cy: box.y - 22 + 19,
		r: 19,
		...paintOf$1(data, fill)
	}), ...body];
}
/** A legend row's swatch for a shape drawn from its outline. */
function shapeSwatchPrims(entry, x, y, size) {
	const own = outlineOf(entry.shape);
	if (!own) return [];
	const height = round(size * own.swatch);
	const box = {
		x,
		y: y + (size - height) / 2,
		width: size,
		height
	};
	const scale = own.swatchScale ?? size / 70;
	const fill = entry.colour || "#90a4ae";
	const patterned = entry.border === "Dashed" || entry.border === "Dotted";
	const stroke = {
		stroke: patterned ? "#1c2b4a" : NODE_STROKE,
		strokeWidth: patterned ? 1.25 : 1,
		...swatchDash(entry.border, 1.25)
	};
	const lines = own.lines?.(box, scale);
	const prims = [
		prim("path", {
			d: own.path(box, scale),
			fill,
			...stroke
		}),
		...shadePrims(own, box, scale),
		...lines ? [prim("path", {
			d: lines,
			fill: "none",
			...stroke
		})] : []
	];
	return isHatched(entry) ? hatched(prims, fill) : prims;
}
// src/marks.ts
var HALF$1 = 8;
var GAP = 4;
/** Where a perspective's badge starts on the top edge: past a round
corner, and past a change glyph, which it would otherwise cover. */
function perspectiveInset(data, box) {
	if (textBelow(data)) return 0;
	const own = box && outlineOf(data.shape);
	if (!own) return data.marks?.glyph?.change ? 24 : 8;
	const whole = {
		x: 0,
		y: 0,
		...box
	};
	const { left, dy } = own.glyph(whole, HALF$1);
	const beside = data.marks?.glyph?.change && dy < box.height / 2 ? left + HALF$1 : 0;
	return Math.max(8, own.top(whole).left, beside);
}
/**
* The marks on a box. `box` is the box itself, without a person's head.
* `taken` is how much of the top edge a perspective's badge already uses,
* from the left.
*/
function markPrims(data, box, taken = 0) {
	const corner = topCorner(data, box);
	const glyph = data.marks?.glyph;
	const { left, right, dy, dyRight = dy } = glyphCentre(data, box, HALF$1);
	const disc = glyph?.state && dyRight < box.height / 2 ? right + HALF$1 + GAP : 0;
	const end = box.x + box.width - Math.max(corner.right, 8, disc);
	const below = textBelow(data);
	const row = badgeRow(data.marks?.badges, BOX_PILL, data.notation, below ? nodeWidth(data) : end - box.x - Math.max(corner.left, 8) - taken);
	return [
		...changeGlyph(glyph, box.x + left, box.y + dy),
		...stateGlyph(glyph, box.x + box.width - right, box.y + dyRight),
		...row.prims(corner.centred || below ? box.x + (box.width - row.width) / 2 : end - row.width, box.y + corner.drop)
	];
}
/** A boundary's marks, in a row on its top edge: its corners hold its
label, or the Studio's collapse control. */
function boundaryMarkPrims(data, box) {
	const glyph = data.marks?.glyph;
	const row = badgeRow(data.marks?.badges, BOX_PILL, data.notation, box.width / 2);
	let at = box.x + box.width - 14;
	const place = (width) => {
		at -= width;
		const left = at;
		at -= GAP;
		return left;
	};
	return [
		...glyph?.state ? stateGlyph(glyph, place(16) + HALF$1, box.y) : [],
		...row.width ? row.prims(place(row.width), box.y) : [],
		...glyph?.change ? changeGlyph(glyph, place(16) + HALF$1, box.y) : []
	];
}
/** The colour the style chose for the label's words, if it did. */
var labelColour = (data, line) => data.notation?.labelColor === "line" ? line : data.notation?.labelColor;
/** A glyph beside words is no taller than their line. */
var SMALL = .75;
var GLYPH_GAP = 3;
/** The line's glyphs in a row from `x`, their middle on `y`. */
function glyphRow(marks, scale) {
	const drawn = [changeGlyph, stateGlyph].filter((glyph) => glyph(marks?.glyph, 0, 0).length);
	const size = 16 * scale;
	return {
		width: drawn.length ? drawn.length * (size + GLYPH_GAP) - GLYPH_GAP : 0,
		prims: (x, y) => drawn.map((glyph, i) => {
			return group({ transform: `translate(${round(x + i * (size + GLYPH_GAP) + size / 2)} ${round(y)}) scale(${scale})` }, glyph(marks?.glyph, 0, 0));
		})
	};
}
/** Whether the line has a label to draw, words or not. */
var hasLabel = (data) => Boolean(data.label || data.marks?.badges?.length || data.marks?.glyph);
function edgeLabelLayout(data) {
	const type = edgeLabelType(data);
	if (data.marks?.glyph && !data.label && !data.marks.badges?.length) {
		const alone = glyphRow(data.marks, 1);
		return {
			marked: true,
			bare: true,
			type,
			lines: [""],
			after: alone.width,
			afterPrims: alone.prims,
			width: alone.width,
			height: 16
		};
	}
	const box = data.label ? edgeLabelBox(data.label, type) : {
		lines: [""],
		width: 12,
		height: type.leading + 4
	};
	const row = badgeRow(data.marks?.badges, LINE_PILL, data.notation);
	const signs = glyphRow(data.marks, SMALL);
	const gap = (row.width || signs.width) && data.label ? 6 : 0;
	const between = row.width && signs.width ? GLYPH_GAP : 0;
	const after = gap + signs.width + between + row.width;
	const first = measureText(box.lines[0], type.size) + after;
	return {
		marked: after > 0,
		bare: false,
		type,
		lines: box.lines,
		after,
		afterPrims: (x, y) => [...signs.prims(x + gap, y), ...row.width ? [group({}, row.prims(x + gap + signs.width + between, y))] : []],
		width: Math.max(box.width, first + 12),
		height: box.height
	};
}
// src/edgeDefaults.ts
/**
* Relationship line colour.
*
* **A deliberate divergence from upstream**, which is worth knowing before
* anyone "corrects" it. Structurizr's light-mode default is `#444444`
* (`structurizr-ui.js`, `LIGHT_MODE_DEFAULTS.color`), and this used to
* match it — but at 9.7:1 against white it reads as heavy ink, and
* relationships are supporting detail rather than the subject of a C4
* diagram.
*
* `#707070` is 4.95:1 on white: clearly lighter, still well above the 3:1
* WCAG 1.4.11 floor for non-text. Going further washes out fast — `#999999`
* is 2.85:1 and fails it. A workspace that wants upstream's weight back can
* say so in its own `styles`, which override this.
*/
var EDGE_COLOUR = "#707070";
/** Upstream's default, and unchanged. */
var EDGE_LINE_STYLE = "dashed";
/** The line style a relationship's style names, or the default. */
var asEdgeLineStyle = (value) => value === "solid" || value === "dashed" || value === "dotted" ? value : EDGE_LINE_STYLE;
// ../../node_modules/lodash/_listCacheClear.js
var require__listCacheClear = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Removes all key-value entries from the list cache.
	*
	* @private
	* @name clear
	* @memberOf ListCache
	*/
	function listCacheClear() {
		this.__data__ = [];
		this.size = 0;
	}
	module.exports = listCacheClear;
}));
// ../../node_modules/lodash/eq.js
var require_eq = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Performs a
	* [`SameValueZero`](http://ecma-international.org/ecma-262/7.0/#sec-samevaluezero)
	* comparison between two values to determine if they are equivalent.
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Lang
	* @param {*} value The value to compare.
	* @param {*} other The other value to compare.
	* @returns {boolean} Returns `true` if the values are equivalent, else `false`.
	* @example
	*
	* var object = { 'a': 1 };
	* var other = { 'a': 1 };
	*
	* _.eq(object, object);
	* // => true
	*
	* _.eq(object, other);
	* // => false
	*
	* _.eq('a', 'a');
	* // => true
	*
	* _.eq('a', Object('a'));
	* // => false
	*
	* _.eq(NaN, NaN);
	* // => true
	*/
	function eq(value, other) {
		return value === other || value !== value && other !== other;
	}
	module.exports = eq;
}));
// ../../node_modules/lodash/_assocIndexOf.js
var require__assocIndexOf = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var eq = require_eq();
	/**
	* Gets the index at which the `key` is found in `array` of key-value pairs.
	*
	* @private
	* @param {Array} array The array to inspect.
	* @param {*} key The key to search for.
	* @returns {number} Returns the index of the matched value, else `-1`.
	*/
	function assocIndexOf(array, key) {
		var length = array.length;
		while (length--) if (eq(array[length][0], key)) return length;
		return -1;
	}
	module.exports = assocIndexOf;
}));
// ../../node_modules/lodash/_listCacheDelete.js
var require__listCacheDelete = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var assocIndexOf = require__assocIndexOf();
	/** Built-in value references. */
	var splice = Array.prototype.splice;
	/**
	* Removes `key` and its value from the list cache.
	*
	* @private
	* @name delete
	* @memberOf ListCache
	* @param {string} key The key of the value to remove.
	* @returns {boolean} Returns `true` if the entry was removed, else `false`.
	*/
	function listCacheDelete(key) {
		var data = this.__data__, index = assocIndexOf(data, key);
		if (index < 0) return false;
		if (index == data.length - 1) data.pop();
		else splice.call(data, index, 1);
		--this.size;
		return true;
	}
	module.exports = listCacheDelete;
}));
// ../../node_modules/lodash/_listCacheGet.js
var require__listCacheGet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var assocIndexOf = require__assocIndexOf();
	/**
	* Gets the list cache value for `key`.
	*
	* @private
	* @name get
	* @memberOf ListCache
	* @param {string} key The key of the value to get.
	* @returns {*} Returns the entry value.
	*/
	function listCacheGet(key) {
		var data = this.__data__, index = assocIndexOf(data, key);
		return index < 0 ? void 0 : data[index][1];
	}
	module.exports = listCacheGet;
}));
// ../../node_modules/lodash/_listCacheHas.js
var require__listCacheHas = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var assocIndexOf = require__assocIndexOf();
	/**
	* Checks if a list cache value for `key` exists.
	*
	* @private
	* @name has
	* @memberOf ListCache
	* @param {string} key The key of the entry to check.
	* @returns {boolean} Returns `true` if an entry for `key` exists, else `false`.
	*/
	function listCacheHas(key) {
		return assocIndexOf(this.__data__, key) > -1;
	}
	module.exports = listCacheHas;
}));
// ../../node_modules/lodash/_listCacheSet.js
var require__listCacheSet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var assocIndexOf = require__assocIndexOf();
	/**
	* Sets the list cache `key` to `value`.
	*
	* @private
	* @name set
	* @memberOf ListCache
	* @param {string} key The key of the value to set.
	* @param {*} value The value to set.
	* @returns {Object} Returns the list cache instance.
	*/
	function listCacheSet(key, value) {
		var data = this.__data__, index = assocIndexOf(data, key);
		if (index < 0) {
			++this.size;
			data.push([key, value]);
		} else data[index][1] = value;
		return this;
	}
	module.exports = listCacheSet;
}));
// ../../node_modules/lodash/_ListCache.js
var require__ListCache = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var listCacheClear = require__listCacheClear(), listCacheDelete = require__listCacheDelete(), listCacheGet = require__listCacheGet(), listCacheHas = require__listCacheHas(), listCacheSet = require__listCacheSet();
	/**
	* Creates an list cache object.
	*
	* @private
	* @constructor
	* @param {Array} [entries] The key-value pairs to cache.
	*/
	function ListCache(entries) {
		var index = -1, length = entries == null ? 0 : entries.length;
		this.clear();
		while (++index < length) {
			var entry = entries[index];
			this.set(entry[0], entry[1]);
		}
	}
	ListCache.prototype.clear = listCacheClear;
	ListCache.prototype["delete"] = listCacheDelete;
	ListCache.prototype.get = listCacheGet;
	ListCache.prototype.has = listCacheHas;
	ListCache.prototype.set = listCacheSet;
	module.exports = ListCache;
}));
// ../../node_modules/lodash/_stackClear.js
var require__stackClear = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var ListCache = require__ListCache();
	/**
	* Removes all key-value entries from the stack.
	*
	* @private
	* @name clear
	* @memberOf Stack
	*/
	function stackClear() {
		this.__data__ = new ListCache();
		this.size = 0;
	}
	module.exports = stackClear;
}));
// ../../node_modules/lodash/_stackDelete.js
var require__stackDelete = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Removes `key` and its value from the stack.
	*
	* @private
	* @name delete
	* @memberOf Stack
	* @param {string} key The key of the value to remove.
	* @returns {boolean} Returns `true` if the entry was removed, else `false`.
	*/
	function stackDelete(key) {
		var data = this.__data__, result = data["delete"](key);
		this.size = data.size;
		return result;
	}
	module.exports = stackDelete;
}));
// ../../node_modules/lodash/_stackGet.js
var require__stackGet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Gets the stack value for `key`.
	*
	* @private
	* @name get
	* @memberOf Stack
	* @param {string} key The key of the value to get.
	* @returns {*} Returns the entry value.
	*/
	function stackGet(key) {
		return this.__data__.get(key);
	}
	module.exports = stackGet;
}));
// ../../node_modules/lodash/_stackHas.js
var require__stackHas = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Checks if a stack value for `key` exists.
	*
	* @private
	* @name has
	* @memberOf Stack
	* @param {string} key The key of the entry to check.
	* @returns {boolean} Returns `true` if an entry for `key` exists, else `false`.
	*/
	function stackHas(key) {
		return this.__data__.has(key);
	}
	module.exports = stackHas;
}));
// ../../node_modules/lodash/_freeGlobal.js
var require__freeGlobal = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = typeof global == "object" && global && global.Object === Object && global;
}));
// ../../node_modules/lodash/_root.js
var require__root = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var freeGlobal = require__freeGlobal();
	/** Detect free variable `self`. */
	var freeSelf = typeof self == "object" && self && self.Object === Object && self;
	module.exports = freeGlobal || freeSelf || Function("return this")();
}));
// ../../node_modules/lodash/_Symbol.js
var require__Symbol = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__root().Symbol;
}));
// ../../node_modules/lodash/_getRawTag.js
var require__getRawTag = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Symbol = require__Symbol();
	/** Used for built-in method references. */
	var objectProto = Object.prototype;
	/** Used to check objects for own properties. */
	var hasOwnProperty = objectProto.hasOwnProperty;
	/**
	* Used to resolve the
	* [`toStringTag`](http://ecma-international.org/ecma-262/7.0/#sec-object.prototype.tostring)
	* of values.
	*/
	var nativeObjectToString = objectProto.toString;
	/** Built-in value references. */
	var symToStringTag = Symbol ? Symbol.toStringTag : void 0;
	/**
	* A specialized version of `baseGetTag` which ignores `Symbol.toStringTag` values.
	*
	* @private
	* @param {*} value The value to query.
	* @returns {string} Returns the raw `toStringTag`.
	*/
	function getRawTag(value) {
		var isOwn = hasOwnProperty.call(value, symToStringTag), tag = value[symToStringTag];
		try {
			value[symToStringTag] = void 0;
			var unmasked = true;
		} catch (e) {}
		var result = nativeObjectToString.call(value);
		if (unmasked) {
			if (isOwn) value[symToStringTag] = tag;
			else delete value[symToStringTag];
		}
		return result;
	}
	module.exports = getRawTag;
}));
// ../../node_modules/lodash/_objectToString.js
var require__objectToString = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Used to resolve the
	* [`toStringTag`](http://ecma-international.org/ecma-262/7.0/#sec-object.prototype.tostring)
	* of values.
	*/
	var nativeObjectToString = Object.prototype.toString;
	/**
	* Converts `value` to a string using `Object.prototype.toString`.
	*
	* @private
	* @param {*} value The value to convert.
	* @returns {string} Returns the converted string.
	*/
	function objectToString(value) {
		return nativeObjectToString.call(value);
	}
	module.exports = objectToString;
}));
// ../../node_modules/lodash/_baseGetTag.js
var require__baseGetTag = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Symbol = require__Symbol(), getRawTag = require__getRawTag(), objectToString = require__objectToString();
	/** `Object#toString` result references. */
	var nullTag = "[object Null]", undefinedTag = "[object Undefined]";
	/** Built-in value references. */
	var symToStringTag = Symbol ? Symbol.toStringTag : void 0;
	/**
	* The base implementation of `getTag` without fallbacks for buggy environments.
	*
	* @private
	* @param {*} value The value to query.
	* @returns {string} Returns the `toStringTag`.
	*/
	function baseGetTag(value) {
		if (value == null) return value === void 0 ? undefinedTag : nullTag;
		return symToStringTag && symToStringTag in Object(value) ? getRawTag(value) : objectToString(value);
	}
	module.exports = baseGetTag;
}));
// ../../node_modules/lodash/isObject.js
var require_isObject = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Checks if `value` is the
	* [language type](http://www.ecma-international.org/ecma-262/7.0/#sec-ecmascript-language-types)
	* of `Object`. (e.g. arrays, functions, objects, regexes, `new Number(0)`, and `new String('')`)
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is an object, else `false`.
	* @example
	*
	* _.isObject({});
	* // => true
	*
	* _.isObject([1, 2, 3]);
	* // => true
	*
	* _.isObject(_.noop);
	* // => true
	*
	* _.isObject(null);
	* // => false
	*/
	function isObject(value) {
		var type = typeof value;
		return value != null && (type == "object" || type == "function");
	}
	module.exports = isObject;
}));
// ../../node_modules/lodash/isFunction.js
var require_isFunction = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGetTag = require__baseGetTag(), isObject = require_isObject();
	/** `Object#toString` result references. */
	var asyncTag = "[object AsyncFunction]", funcTag = "[object Function]", genTag = "[object GeneratorFunction]", proxyTag = "[object Proxy]";
	/**
	* Checks if `value` is classified as a `Function` object.
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a function, else `false`.
	* @example
	*
	* _.isFunction(_);
	* // => true
	*
	* _.isFunction(/abc/);
	* // => false
	*/
	function isFunction(value) {
		if (!isObject(value)) return false;
		var tag = baseGetTag(value);
		return tag == funcTag || tag == genTag || tag == asyncTag || tag == proxyTag;
	}
	module.exports = isFunction;
}));
// ../../node_modules/lodash/_coreJsData.js
var require__coreJsData = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__root()["__core-js_shared__"];
}));
// ../../node_modules/lodash/_isMasked.js
var require__isMasked = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var coreJsData = require__coreJsData();
	/** Used to detect methods masquerading as native. */
	var maskSrcKey = function() {
		var uid = /[^.]+$/.exec(coreJsData && coreJsData.keys && coreJsData.keys.IE_PROTO || "");
		return uid ? "Symbol(src)_1." + uid : "";
	}();
	/**
	* Checks if `func` has its source masked.
	*
	* @private
	* @param {Function} func The function to check.
	* @returns {boolean} Returns `true` if `func` is masked, else `false`.
	*/
	function isMasked(func) {
		return !!maskSrcKey && maskSrcKey in func;
	}
	module.exports = isMasked;
}));
// ../../node_modules/lodash/_toSource.js
var require__toSource = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used to resolve the decompiled source of functions. */
	var funcToString = Function.prototype.toString;
	/**
	* Converts `func` to its source code.
	*
	* @private
	* @param {Function} func The function to convert.
	* @returns {string} Returns the source code.
	*/
	function toSource(func) {
		if (func != null) {
			try {
				return funcToString.call(func);
			} catch (e) {}
			try {
				return func + "";
			} catch (e) {}
		}
		return "";
	}
	module.exports = toSource;
}));
// ../../node_modules/lodash/_baseIsNative.js
var require__baseIsNative = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isFunction = require_isFunction(), isMasked = require__isMasked(), isObject = require_isObject(), toSource = require__toSource();
	/**
	* Used to match `RegExp`
	* [syntax characters](http://ecma-international.org/ecma-262/7.0/#sec-patterns).
	*/
	var reRegExpChar = /[\\^$.*+?()[\]{}|]/g;
	/** Used to detect host constructors (Safari). */
	var reIsHostCtor = /^\[object .+?Constructor\]$/;
	/** Used for built-in method references. */
	var funcProto = Function.prototype, objectProto = Object.prototype;
	/** Used to resolve the decompiled source of functions. */
	var funcToString = funcProto.toString;
	/** Used to check objects for own properties. */
	var hasOwnProperty = objectProto.hasOwnProperty;
	/** Used to detect if a method is native. */
	var reIsNative = RegExp("^" + funcToString.call(hasOwnProperty).replace(reRegExpChar, "\\$&").replace(/hasOwnProperty|(function).*?(?=\\\()| for .+?(?=\\\])/g, "$1.*?") + "$");
	/**
	* The base implementation of `_.isNative` without bad shim checks.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a native function,
	*  else `false`.
	*/
	function baseIsNative(value) {
		if (!isObject(value) || isMasked(value)) return false;
		return (isFunction(value) ? reIsNative : reIsHostCtor).test(toSource(value));
	}
	module.exports = baseIsNative;
}));
// ../../node_modules/lodash/_getValue.js
var require__getValue = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Gets the value at `key` of `object`.
	*
	* @private
	* @param {Object} [object] The object to query.
	* @param {string} key The key of the property to get.
	* @returns {*} Returns the property value.
	*/
	function getValue(object, key) {
		return object == null ? void 0 : object[key];
	}
	module.exports = getValue;
}));
// ../../node_modules/lodash/_getNative.js
var require__getNative = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIsNative = require__baseIsNative(), getValue = require__getValue();
	/**
	* Gets the native function at `key` of `object`.
	*
	* @private
	* @param {Object} object The object to query.
	* @param {string} key The key of the method to get.
	* @returns {*} Returns the function if it's native, else `undefined`.
	*/
	function getNative(object, key) {
		var value = getValue(object, key);
		return baseIsNative(value) ? value : void 0;
	}
	module.exports = getNative;
}));
// ../../node_modules/lodash/_Map.js
var require__Map = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__getNative()(require__root(), "Map");
}));
// ../../node_modules/lodash/_nativeCreate.js
var require__nativeCreate = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__getNative()(Object, "create");
}));
// ../../node_modules/lodash/_hashClear.js
var require__hashClear = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var nativeCreate = require__nativeCreate();
	/**
	* Removes all key-value entries from the hash.
	*
	* @private
	* @name clear
	* @memberOf Hash
	*/
	function hashClear() {
		this.__data__ = nativeCreate ? nativeCreate(null) : {};
		this.size = 0;
	}
	module.exports = hashClear;
}));
// ../../node_modules/lodash/_hashDelete.js
var require__hashDelete = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Removes `key` and its value from the hash.
	*
	* @private
	* @name delete
	* @memberOf Hash
	* @param {Object} hash The hash to modify.
	* @param {string} key The key of the value to remove.
	* @returns {boolean} Returns `true` if the entry was removed, else `false`.
	*/
	function hashDelete(key) {
		var result = this.has(key) && delete this.__data__[key];
		this.size -= result ? 1 : 0;
		return result;
	}
	module.exports = hashDelete;
}));
// ../../node_modules/lodash/_hashGet.js
var require__hashGet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var nativeCreate = require__nativeCreate();
	/** Used to stand-in for `undefined` hash values. */
	var HASH_UNDEFINED = "__lodash_hash_undefined__";
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* Gets the hash value for `key`.
	*
	* @private
	* @name get
	* @memberOf Hash
	* @param {string} key The key of the value to get.
	* @returns {*} Returns the entry value.
	*/
	function hashGet(key) {
		var data = this.__data__;
		if (nativeCreate) {
			var result = data[key];
			return result === HASH_UNDEFINED ? void 0 : result;
		}
		return hasOwnProperty.call(data, key) ? data[key] : void 0;
	}
	module.exports = hashGet;
}));
// ../../node_modules/lodash/_hashHas.js
var require__hashHas = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var nativeCreate = require__nativeCreate();
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* Checks if a hash value for `key` exists.
	*
	* @private
	* @name has
	* @memberOf Hash
	* @param {string} key The key of the entry to check.
	* @returns {boolean} Returns `true` if an entry for `key` exists, else `false`.
	*/
	function hashHas(key) {
		var data = this.__data__;
		return nativeCreate ? data[key] !== void 0 : hasOwnProperty.call(data, key);
	}
	module.exports = hashHas;
}));
// ../../node_modules/lodash/_hashSet.js
var require__hashSet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var nativeCreate = require__nativeCreate();
	/** Used to stand-in for `undefined` hash values. */
	var HASH_UNDEFINED = "__lodash_hash_undefined__";
	/**
	* Sets the hash `key` to `value`.
	*
	* @private
	* @name set
	* @memberOf Hash
	* @param {string} key The key of the value to set.
	* @param {*} value The value to set.
	* @returns {Object} Returns the hash instance.
	*/
	function hashSet(key, value) {
		var data = this.__data__;
		this.size += this.has(key) ? 0 : 1;
		data[key] = nativeCreate && value === void 0 ? HASH_UNDEFINED : value;
		return this;
	}
	module.exports = hashSet;
}));
// ../../node_modules/lodash/_Hash.js
var require__Hash = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var hashClear = require__hashClear(), hashDelete = require__hashDelete(), hashGet = require__hashGet(), hashHas = require__hashHas(), hashSet = require__hashSet();
	/**
	* Creates a hash object.
	*
	* @private
	* @constructor
	* @param {Array} [entries] The key-value pairs to cache.
	*/
	function Hash(entries) {
		var index = -1, length = entries == null ? 0 : entries.length;
		this.clear();
		while (++index < length) {
			var entry = entries[index];
			this.set(entry[0], entry[1]);
		}
	}
	Hash.prototype.clear = hashClear;
	Hash.prototype["delete"] = hashDelete;
	Hash.prototype.get = hashGet;
	Hash.prototype.has = hashHas;
	Hash.prototype.set = hashSet;
	module.exports = Hash;
}));
// ../../node_modules/lodash/_mapCacheClear.js
var require__mapCacheClear = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Hash = require__Hash(), ListCache = require__ListCache(), Map = require__Map();
	/**
	* Removes all key-value entries from the map.
	*
	* @private
	* @name clear
	* @memberOf MapCache
	*/
	function mapCacheClear() {
		this.size = 0;
		this.__data__ = {
			"hash": new Hash(),
			"map": new (Map || ListCache)(),
			"string": new Hash()
		};
	}
	module.exports = mapCacheClear;
}));
// ../../node_modules/lodash/_isKeyable.js
var require__isKeyable = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Checks if `value` is suitable for use as unique object key.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is suitable, else `false`.
	*/
	function isKeyable(value) {
		var type = typeof value;
		return type == "string" || type == "number" || type == "symbol" || type == "boolean" ? value !== "__proto__" : value === null;
	}
	module.exports = isKeyable;
}));
// ../../node_modules/lodash/_getMapData.js
var require__getMapData = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isKeyable = require__isKeyable();
	/**
	* Gets the data for `map`.
	*
	* @private
	* @param {Object} map The map to query.
	* @param {string} key The reference key.
	* @returns {*} Returns the map data.
	*/
	function getMapData(map, key) {
		var data = map.__data__;
		return isKeyable(key) ? data[typeof key == "string" ? "string" : "hash"] : data.map;
	}
	module.exports = getMapData;
}));
// ../../node_modules/lodash/_mapCacheDelete.js
var require__mapCacheDelete = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var getMapData = require__getMapData();
	/**
	* Removes `key` and its value from the map.
	*
	* @private
	* @name delete
	* @memberOf MapCache
	* @param {string} key The key of the value to remove.
	* @returns {boolean} Returns `true` if the entry was removed, else `false`.
	*/
	function mapCacheDelete(key) {
		var result = getMapData(this, key)["delete"](key);
		this.size -= result ? 1 : 0;
		return result;
	}
	module.exports = mapCacheDelete;
}));
// ../../node_modules/lodash/_mapCacheGet.js
var require__mapCacheGet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var getMapData = require__getMapData();
	/**
	* Gets the map value for `key`.
	*
	* @private
	* @name get
	* @memberOf MapCache
	* @param {string} key The key of the value to get.
	* @returns {*} Returns the entry value.
	*/
	function mapCacheGet(key) {
		return getMapData(this, key).get(key);
	}
	module.exports = mapCacheGet;
}));
// ../../node_modules/lodash/_mapCacheHas.js
var require__mapCacheHas = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var getMapData = require__getMapData();
	/**
	* Checks if a map value for `key` exists.
	*
	* @private
	* @name has
	* @memberOf MapCache
	* @param {string} key The key of the entry to check.
	* @returns {boolean} Returns `true` if an entry for `key` exists, else `false`.
	*/
	function mapCacheHas(key) {
		return getMapData(this, key).has(key);
	}
	module.exports = mapCacheHas;
}));
// ../../node_modules/lodash/_mapCacheSet.js
var require__mapCacheSet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var getMapData = require__getMapData();
	/**
	* Sets the map `key` to `value`.
	*
	* @private
	* @name set
	* @memberOf MapCache
	* @param {string} key The key of the value to set.
	* @param {*} value The value to set.
	* @returns {Object} Returns the map cache instance.
	*/
	function mapCacheSet(key, value) {
		var data = getMapData(this, key), size = data.size;
		data.set(key, value);
		this.size += data.size == size ? 0 : 1;
		return this;
	}
	module.exports = mapCacheSet;
}));
// ../../node_modules/lodash/_MapCache.js
var require__MapCache = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var mapCacheClear = require__mapCacheClear(), mapCacheDelete = require__mapCacheDelete(), mapCacheGet = require__mapCacheGet(), mapCacheHas = require__mapCacheHas(), mapCacheSet = require__mapCacheSet();
	/**
	* Creates a map cache object to store key-value pairs.
	*
	* @private
	* @constructor
	* @param {Array} [entries] The key-value pairs to cache.
	*/
	function MapCache(entries) {
		var index = -1, length = entries == null ? 0 : entries.length;
		this.clear();
		while (++index < length) {
			var entry = entries[index];
			this.set(entry[0], entry[1]);
		}
	}
	MapCache.prototype.clear = mapCacheClear;
	MapCache.prototype["delete"] = mapCacheDelete;
	MapCache.prototype.get = mapCacheGet;
	MapCache.prototype.has = mapCacheHas;
	MapCache.prototype.set = mapCacheSet;
	module.exports = MapCache;
}));
// ../../node_modules/lodash/_stackSet.js
var require__stackSet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var ListCache = require__ListCache(), Map = require__Map(), MapCache = require__MapCache();
	/**
	* Sets the stack `key` to `value`.
	*
	* @private
	* @name set
	* @memberOf Stack
	* @param {string} key The key of the value to set.
	* @param {*} value The value to set.
	* @returns {Object} Returns the stack cache instance.
	*/
	function stackSet(key, value) {
		var data = this.__data__;
		if (data instanceof ListCache) {
			var pairs = data.__data__;
			if (!Map || pairs.length < 199) {
				pairs.push([key, value]);
				this.size = ++data.size;
				return this;
			}
			data = this.__data__ = new MapCache(pairs);
		}
		data.set(key, value);
		this.size = data.size;
		return this;
	}
	module.exports = stackSet;
}));
// ../../node_modules/lodash/_Stack.js
var require__Stack = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var ListCache = require__ListCache(), stackClear = require__stackClear(), stackDelete = require__stackDelete(), stackGet = require__stackGet(), stackHas = require__stackHas(), stackSet = require__stackSet();
	/**
	* Creates a stack cache object to store key-value pairs.
	*
	* @private
	* @constructor
	* @param {Array} [entries] The key-value pairs to cache.
	*/
	function Stack(entries) {
		var data = this.__data__ = new ListCache(entries);
		this.size = data.size;
	}
	Stack.prototype.clear = stackClear;
	Stack.prototype["delete"] = stackDelete;
	Stack.prototype.get = stackGet;
	Stack.prototype.has = stackHas;
	Stack.prototype.set = stackSet;
	module.exports = Stack;
}));
// ../../node_modules/lodash/_arrayEach.js
var require__arrayEach = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* A specialized version of `_.forEach` for arrays without support for
	* iteratee shorthands.
	*
	* @private
	* @param {Array} [array] The array to iterate over.
	* @param {Function} iteratee The function invoked per iteration.
	* @returns {Array} Returns `array`.
	*/
	function arrayEach(array, iteratee) {
		var index = -1, length = array == null ? 0 : array.length;
		while (++index < length) if (iteratee(array[index], index, array) === false) break;
		return array;
	}
	module.exports = arrayEach;
}));
// ../../node_modules/lodash/_defineProperty.js
var require__defineProperty = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var getNative = require__getNative();
	module.exports = function() {
		try {
			var func = getNative(Object, "defineProperty");
			func({}, "", {});
			return func;
		} catch (e) {}
	}();
}));
// ../../node_modules/lodash/_baseAssignValue.js
var require__baseAssignValue = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var defineProperty = require__defineProperty();
	/**
	* The base implementation of `assignValue` and `assignMergeValue` without
	* value checks.
	*
	* @private
	* @param {Object} object The object to modify.
	* @param {string} key The key of the property to assign.
	* @param {*} value The value to assign.
	*/
	function baseAssignValue(object, key, value) {
		if (key == "__proto__" && defineProperty) defineProperty(object, key, {
			"configurable": true,
			"enumerable": true,
			"value": value,
			"writable": true
		});
		else object[key] = value;
	}
	module.exports = baseAssignValue;
}));
// ../../node_modules/lodash/_assignValue.js
var require__assignValue = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseAssignValue = require__baseAssignValue(), eq = require_eq();
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* Assigns `value` to `key` of `object` if the existing value is not equivalent
	* using [`SameValueZero`](http://ecma-international.org/ecma-262/7.0/#sec-samevaluezero)
	* for equality comparisons.
	*
	* @private
	* @param {Object} object The object to modify.
	* @param {string} key The key of the property to assign.
	* @param {*} value The value to assign.
	*/
	function assignValue(object, key, value) {
		var objValue = object[key];
		if (!(hasOwnProperty.call(object, key) && eq(objValue, value)) || value === void 0 && !(key in object)) baseAssignValue(object, key, value);
	}
	module.exports = assignValue;
}));
// ../../node_modules/lodash/_copyObject.js
var require__copyObject = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var assignValue = require__assignValue(), baseAssignValue = require__baseAssignValue();
	/**
	* Copies properties of `source` to `object`.
	*
	* @private
	* @param {Object} source The object to copy properties from.
	* @param {Array} props The property identifiers to copy.
	* @param {Object} [object={}] The object to copy properties to.
	* @param {Function} [customizer] The function to customize copied values.
	* @returns {Object} Returns `object`.
	*/
	function copyObject(source, props, object, customizer) {
		var isNew = !object;
		object || (object = {});
		var index = -1, length = props.length;
		while (++index < length) {
			var key = props[index];
			var newValue = customizer ? customizer(object[key], source[key], key, object, source) : void 0;
			if (newValue === void 0) newValue = source[key];
			if (isNew) baseAssignValue(object, key, newValue);
			else assignValue(object, key, newValue);
		}
		return object;
	}
	module.exports = copyObject;
}));
// ../../node_modules/lodash/_baseTimes.js
var require__baseTimes = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.times` without support for iteratee shorthands
	* or max array length checks.
	*
	* @private
	* @param {number} n The number of times to invoke `iteratee`.
	* @param {Function} iteratee The function invoked per iteration.
	* @returns {Array} Returns the array of results.
	*/
	function baseTimes(n, iteratee) {
		var index = -1, result = Array(n);
		while (++index < n) result[index] = iteratee(index);
		return result;
	}
	module.exports = baseTimes;
}));
// ../../node_modules/lodash/isObjectLike.js
var require_isObjectLike = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Checks if `value` is object-like. A value is object-like if it's not `null`
	* and has a `typeof` result of "object".
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is object-like, else `false`.
	* @example
	*
	* _.isObjectLike({});
	* // => true
	*
	* _.isObjectLike([1, 2, 3]);
	* // => true
	*
	* _.isObjectLike(_.noop);
	* // => false
	*
	* _.isObjectLike(null);
	* // => false
	*/
	function isObjectLike(value) {
		return value != null && typeof value == "object";
	}
	module.exports = isObjectLike;
}));
// ../../node_modules/lodash/_baseIsArguments.js
var require__baseIsArguments = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGetTag = require__baseGetTag(), isObjectLike = require_isObjectLike();
	/** `Object#toString` result references. */
	var argsTag = "[object Arguments]";
	/**
	* The base implementation of `_.isArguments`.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is an `arguments` object,
	*/
	function baseIsArguments(value) {
		return isObjectLike(value) && baseGetTag(value) == argsTag;
	}
	module.exports = baseIsArguments;
}));
// ../../node_modules/lodash/isArguments.js
var require_isArguments = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIsArguments = require__baseIsArguments(), isObjectLike = require_isObjectLike();
	/** Used for built-in method references. */
	var objectProto = Object.prototype;
	/** Used to check objects for own properties. */
	var hasOwnProperty = objectProto.hasOwnProperty;
	/** Built-in value references. */
	var propertyIsEnumerable = objectProto.propertyIsEnumerable;
	module.exports = baseIsArguments(function() {
		return arguments;
	}()) ? baseIsArguments : function(value) {
		return isObjectLike(value) && hasOwnProperty.call(value, "callee") && !propertyIsEnumerable.call(value, "callee");
	};
}));
// ../../node_modules/lodash/isArray.js
var require_isArray = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = Array.isArray;
}));
// ../../node_modules/lodash/stubFalse.js
var require_stubFalse = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* This method returns `false`.
	*
	* @static
	* @memberOf _
	* @since 4.13.0
	* @category Util
	* @returns {boolean} Returns `false`.
	* @example
	*
	* _.times(2, _.stubFalse);
	* // => [false, false]
	*/
	function stubFalse() {
		return false;
	}
	module.exports = stubFalse;
}));
// ../../node_modules/lodash/isBuffer.js
var require_isBuffer = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var root = require__root(), stubFalse = require_stubFalse();
	/** Detect free variable `exports`. */
	var freeExports = typeof exports == "object" && exports && !exports.nodeType && exports;
	/** Detect free variable `module`. */
	var freeModule = freeExports && typeof module == "object" && module && !module.nodeType && module;
	/** Built-in value references. */
	var Buffer = freeModule && freeModule.exports === freeExports ? root.Buffer : void 0;
	module.exports = (Buffer ? Buffer.isBuffer : void 0) || stubFalse;
}));
// ../../node_modules/lodash/_isIndex.js
var require__isIndex = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used as references for various `Number` constants. */
	var MAX_SAFE_INTEGER = 0x1fffffffffffff;
	/** Used to detect unsigned integer values. */
	var reIsUint = /^(?:0|[1-9]\d*)$/;
	/**
	* Checks if `value` is a valid array-like index.
	*
	* @private
	* @param {*} value The value to check.
	* @param {number} [length=MAX_SAFE_INTEGER] The upper bounds of a valid index.
	* @returns {boolean} Returns `true` if `value` is a valid index, else `false`.
	*/
	function isIndex(value, length) {
		var type = typeof value;
		length = length == null ? MAX_SAFE_INTEGER : length;
		return !!length && (type == "number" || type != "symbol" && reIsUint.test(value)) && value > -1 && value % 1 == 0 && value < length;
	}
	module.exports = isIndex;
}));
// ../../node_modules/lodash/isLength.js
var require_isLength = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used as references for various `Number` constants. */
	var MAX_SAFE_INTEGER = 0x1fffffffffffff;
	/**
	* Checks if `value` is a valid array-like length.
	*
	* **Note:** This method is loosely based on
	* [`ToLength`](http://ecma-international.org/ecma-262/7.0/#sec-tolength).
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a valid length, else `false`.
	* @example
	*
	* _.isLength(3);
	* // => true
	*
	* _.isLength(Number.MIN_VALUE);
	* // => false
	*
	* _.isLength(Infinity);
	* // => false
	*
	* _.isLength('3');
	* // => false
	*/
	function isLength(value) {
		return typeof value == "number" && value > -1 && value % 1 == 0 && value <= MAX_SAFE_INTEGER;
	}
	module.exports = isLength;
}));
// ../../node_modules/lodash/_baseIsTypedArray.js
var require__baseIsTypedArray = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGetTag = require__baseGetTag(), isLength = require_isLength(), isObjectLike = require_isObjectLike();
	/** `Object#toString` result references. */
	var argsTag = "[object Arguments]", arrayTag = "[object Array]", boolTag = "[object Boolean]", dateTag = "[object Date]", errorTag = "[object Error]", funcTag = "[object Function]", mapTag = "[object Map]", numberTag = "[object Number]", objectTag = "[object Object]", regexpTag = "[object RegExp]", setTag = "[object Set]", stringTag = "[object String]", weakMapTag = "[object WeakMap]";
	var arrayBufferTag = "[object ArrayBuffer]", dataViewTag = "[object DataView]", float32Tag = "[object Float32Array]", float64Tag = "[object Float64Array]", int8Tag = "[object Int8Array]", int16Tag = "[object Int16Array]", int32Tag = "[object Int32Array]", uint8Tag = "[object Uint8Array]", uint8ClampedTag = "[object Uint8ClampedArray]", uint16Tag = "[object Uint16Array]", uint32Tag = "[object Uint32Array]";
	/** Used to identify `toStringTag` values of typed arrays. */
	var typedArrayTags = {};
	typedArrayTags[float32Tag] = typedArrayTags[float64Tag] = typedArrayTags[int8Tag] = typedArrayTags[int16Tag] = typedArrayTags[int32Tag] = typedArrayTags[uint8Tag] = typedArrayTags[uint8ClampedTag] = typedArrayTags[uint16Tag] = typedArrayTags[uint32Tag] = true;
	typedArrayTags[argsTag] = typedArrayTags[arrayTag] = typedArrayTags[arrayBufferTag] = typedArrayTags[boolTag] = typedArrayTags[dataViewTag] = typedArrayTags[dateTag] = typedArrayTags[errorTag] = typedArrayTags[funcTag] = typedArrayTags[mapTag] = typedArrayTags[numberTag] = typedArrayTags[objectTag] = typedArrayTags[regexpTag] = typedArrayTags[setTag] = typedArrayTags[stringTag] = typedArrayTags[weakMapTag] = false;
	/**
	* The base implementation of `_.isTypedArray` without Node.js optimizations.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a typed array, else `false`.
	*/
	function baseIsTypedArray(value) {
		return isObjectLike(value) && isLength(value.length) && !!typedArrayTags[baseGetTag(value)];
	}
	module.exports = baseIsTypedArray;
}));
// ../../node_modules/lodash/_baseUnary.js
var require__baseUnary = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.unary` without support for storing metadata.
	*
	* @private
	* @param {Function} func The function to cap arguments for.
	* @returns {Function} Returns the new capped function.
	*/
	function baseUnary(func) {
		return function(value) {
			return func(value);
		};
	}
	module.exports = baseUnary;
}));
// ../../node_modules/lodash/_nodeUtil.js
var require__nodeUtil = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var freeGlobal = require__freeGlobal();
	/** Detect free variable `exports`. */
	var freeExports = typeof exports == "object" && exports && !exports.nodeType && exports;
	/** Detect free variable `module`. */
	var freeModule = freeExports && typeof module == "object" && module && !module.nodeType && module;
	/** Detect free variable `process` from Node.js. */
	var freeProcess = freeModule && freeModule.exports === freeExports && freeGlobal.process;
	module.exports = function() {
		try {
			var types = freeModule && freeModule.require && freeModule.require("util").types;
			if (types) return types;
			return freeProcess && freeProcess.binding && freeProcess.binding("util");
		} catch (e) {}
	}();
}));
// ../../node_modules/lodash/isTypedArray.js
var require_isTypedArray = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIsTypedArray = require__baseIsTypedArray(), baseUnary = require__baseUnary(), nodeUtil = require__nodeUtil();
	var nodeIsTypedArray = nodeUtil && nodeUtil.isTypedArray;
	module.exports = nodeIsTypedArray ? baseUnary(nodeIsTypedArray) : baseIsTypedArray;
}));
// ../../node_modules/lodash/_arrayLikeKeys.js
var require__arrayLikeKeys = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseTimes = require__baseTimes(), isArguments = require_isArguments(), isArray = require_isArray(), isBuffer = require_isBuffer(), isIndex = require__isIndex(), isTypedArray = require_isTypedArray();
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* Creates an array of the enumerable property names of the array-like `value`.
	*
	* @private
	* @param {*} value The value to query.
	* @param {boolean} inherited Specify returning inherited property names.
	* @returns {Array} Returns the array of property names.
	*/
	function arrayLikeKeys(value, inherited) {
		var isArr = isArray(value), isArg = !isArr && isArguments(value), isBuff = !isArr && !isArg && isBuffer(value), isType = !isArr && !isArg && !isBuff && isTypedArray(value), skipIndexes = isArr || isArg || isBuff || isType, result = skipIndexes ? baseTimes(value.length, String) : [], length = result.length;
		for (var key in value) if ((inherited || hasOwnProperty.call(value, key)) && !(skipIndexes && (key == "length" || isBuff && (key == "offset" || key == "parent") || isType && (key == "buffer" || key == "byteLength" || key == "byteOffset") || isIndex(key, length)))) result.push(key);
		return result;
	}
	module.exports = arrayLikeKeys;
}));
// ../../node_modules/lodash/_isPrototype.js
var require__isPrototype = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used for built-in method references. */
	var objectProto = Object.prototype;
	/**
	* Checks if `value` is likely a prototype object.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a prototype, else `false`.
	*/
	function isPrototype(value) {
		var Ctor = value && value.constructor;
		return value === (typeof Ctor == "function" && Ctor.prototype || objectProto);
	}
	module.exports = isPrototype;
}));
// ../../node_modules/lodash/_overArg.js
var require__overArg = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Creates a unary function that invokes `func` with its argument transformed.
	*
	* @private
	* @param {Function} func The function to wrap.
	* @param {Function} transform The argument transform.
	* @returns {Function} Returns the new function.
	*/
	function overArg(func, transform) {
		return function(arg) {
			return func(transform(arg));
		};
	}
	module.exports = overArg;
}));
// ../../node_modules/lodash/_nativeKeys.js
var require__nativeKeys = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__overArg()(Object.keys, Object);
}));
// ../../node_modules/lodash/_baseKeys.js
var require__baseKeys = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isPrototype = require__isPrototype(), nativeKeys = require__nativeKeys();
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* The base implementation of `_.keys` which doesn't treat sparse arrays as dense.
	*
	* @private
	* @param {Object} object The object to query.
	* @returns {Array} Returns the array of property names.
	*/
	function baseKeys(object) {
		if (!isPrototype(object)) return nativeKeys(object);
		var result = [];
		for (var key in Object(object)) if (hasOwnProperty.call(object, key) && key != "constructor") result.push(key);
		return result;
	}
	module.exports = baseKeys;
}));
// ../../node_modules/lodash/isArrayLike.js
var require_isArrayLike = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isFunction = require_isFunction(), isLength = require_isLength();
	/**
	* Checks if `value` is array-like. A value is considered array-like if it's
	* not a function and has a `value.length` that's an integer greater than or
	* equal to `0` and less than or equal to `Number.MAX_SAFE_INTEGER`.
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is array-like, else `false`.
	* @example
	*
	* _.isArrayLike([1, 2, 3]);
	* // => true
	*
	* _.isArrayLike(document.body.children);
	* // => true
	*
	* _.isArrayLike('abc');
	* // => true
	*
	* _.isArrayLike(_.noop);
	* // => false
	*/
	function isArrayLike(value) {
		return value != null && isLength(value.length) && !isFunction(value);
	}
	module.exports = isArrayLike;
}));
// ../../node_modules/lodash/keys.js
var require_keys = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayLikeKeys = require__arrayLikeKeys(), baseKeys = require__baseKeys(), isArrayLike = require_isArrayLike();
	/**
	* Creates an array of the own enumerable property names of `object`.
	*
	* **Note:** Non-object values are coerced to objects. See the
	* [ES spec](http://ecma-international.org/ecma-262/7.0/#sec-object.keys)
	* for more details.
	*
	* @static
	* @since 0.1.0
	* @memberOf _
	* @category Object
	* @param {Object} object The object to query.
	* @returns {Array} Returns the array of property names.
	* @example
	*
	* function Foo() {
	*   this.a = 1;
	*   this.b = 2;
	* }
	*
	* Foo.prototype.c = 3;
	*
	* _.keys(new Foo);
	* // => ['a', 'b'] (iteration order is not guaranteed)
	*
	* _.keys('hi');
	* // => ['0', '1']
	*/
	function keys(object) {
		return isArrayLike(object) ? arrayLikeKeys(object) : baseKeys(object);
	}
	module.exports = keys;
}));
// ../../node_modules/lodash/_baseAssign.js
var require__baseAssign = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var copyObject = require__copyObject(), keys = require_keys();
	/**
	* The base implementation of `_.assign` without support for multiple sources
	* or `customizer` functions.
	*
	* @private
	* @param {Object} object The destination object.
	* @param {Object} source The source object.
	* @returns {Object} Returns `object`.
	*/
	function baseAssign(object, source) {
		return object && copyObject(source, keys(source), object);
	}
	module.exports = baseAssign;
}));
// ../../node_modules/lodash/_nativeKeysIn.js
var require__nativeKeysIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* This function is like
	* [`Object.keys`](http://ecma-international.org/ecma-262/7.0/#sec-object.keys)
	* except that it includes inherited enumerable properties.
	*
	* @private
	* @param {Object} object The object to query.
	* @returns {Array} Returns the array of property names.
	*/
	function nativeKeysIn(object) {
		var result = [];
		if (object != null) for (var key in Object(object)) result.push(key);
		return result;
	}
	module.exports = nativeKeysIn;
}));
// ../../node_modules/lodash/_baseKeysIn.js
var require__baseKeysIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isObject = require_isObject(), isPrototype = require__isPrototype(), nativeKeysIn = require__nativeKeysIn();
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* The base implementation of `_.keysIn` which doesn't treat sparse arrays as dense.
	*
	* @private
	* @param {Object} object The object to query.
	* @returns {Array} Returns the array of property names.
	*/
	function baseKeysIn(object) {
		if (!isObject(object)) return nativeKeysIn(object);
		var isProto = isPrototype(object), result = [];
		for (var key in object) if (!(key == "constructor" && (isProto || !hasOwnProperty.call(object, key)))) result.push(key);
		return result;
	}
	module.exports = baseKeysIn;
}));
// ../../node_modules/lodash/keysIn.js
var require_keysIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayLikeKeys = require__arrayLikeKeys(), baseKeysIn = require__baseKeysIn(), isArrayLike = require_isArrayLike();
	/**
	* Creates an array of the own and inherited enumerable property names of `object`.
	*
	* **Note:** Non-object values are coerced to objects.
	*
	* @static
	* @memberOf _
	* @since 3.0.0
	* @category Object
	* @param {Object} object The object to query.
	* @returns {Array} Returns the array of property names.
	* @example
	*
	* function Foo() {
	*   this.a = 1;
	*   this.b = 2;
	* }
	*
	* Foo.prototype.c = 3;
	*
	* _.keysIn(new Foo);
	* // => ['a', 'b', 'c'] (iteration order is not guaranteed)
	*/
	function keysIn(object) {
		return isArrayLike(object) ? arrayLikeKeys(object, true) : baseKeysIn(object);
	}
	module.exports = keysIn;
}));
// ../../node_modules/lodash/_baseAssignIn.js
var require__baseAssignIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var copyObject = require__copyObject(), keysIn = require_keysIn();
	/**
	* The base implementation of `_.assignIn` without support for multiple sources
	* or `customizer` functions.
	*
	* @private
	* @param {Object} object The destination object.
	* @param {Object} source The source object.
	* @returns {Object} Returns `object`.
	*/
	function baseAssignIn(object, source) {
		return object && copyObject(source, keysIn(source), object);
	}
	module.exports = baseAssignIn;
}));
// ../../node_modules/lodash/_cloneBuffer.js
var require__cloneBuffer = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var root = require__root();
	/** Detect free variable `exports`. */
	var freeExports = typeof exports == "object" && exports && !exports.nodeType && exports;
	/** Detect free variable `module`. */
	var freeModule = freeExports && typeof module == "object" && module && !module.nodeType && module;
	/** Built-in value references. */
	var Buffer = freeModule && freeModule.exports === freeExports ? root.Buffer : void 0, allocUnsafe = Buffer ? Buffer.allocUnsafe : void 0;
	/**
	* Creates a clone of  `buffer`.
	*
	* @private
	* @param {Buffer} buffer The buffer to clone.
	* @param {boolean} [isDeep] Specify a deep clone.
	* @returns {Buffer} Returns the cloned buffer.
	*/
	function cloneBuffer(buffer, isDeep) {
		if (isDeep) return buffer.slice();
		var length = buffer.length, result = allocUnsafe ? allocUnsafe(length) : new buffer.constructor(length);
		buffer.copy(result);
		return result;
	}
	module.exports = cloneBuffer;
}));
// ../../node_modules/lodash/_copyArray.js
var require__copyArray = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Copies the values of `source` to `array`.
	*
	* @private
	* @param {Array} source The array to copy values from.
	* @param {Array} [array=[]] The array to copy values to.
	* @returns {Array} Returns `array`.
	*/
	function copyArray(source, array) {
		var index = -1, length = source.length;
		array || (array = Array(length));
		while (++index < length) array[index] = source[index];
		return array;
	}
	module.exports = copyArray;
}));
// ../../node_modules/lodash/_arrayFilter.js
var require__arrayFilter = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* A specialized version of `_.filter` for arrays without support for
	* iteratee shorthands.
	*
	* @private
	* @param {Array} [array] The array to iterate over.
	* @param {Function} predicate The function invoked per iteration.
	* @returns {Array} Returns the new filtered array.
	*/
	function arrayFilter(array, predicate) {
		var index = -1, length = array == null ? 0 : array.length, resIndex = 0, result = [];
		while (++index < length) {
			var value = array[index];
			if (predicate(value, index, array)) result[resIndex++] = value;
		}
		return result;
	}
	module.exports = arrayFilter;
}));
// ../../node_modules/lodash/stubArray.js
var require_stubArray = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* This method returns a new empty array.
	*
	* @static
	* @memberOf _
	* @since 4.13.0
	* @category Util
	* @returns {Array} Returns the new empty array.
	* @example
	*
	* var arrays = _.times(2, _.stubArray);
	*
	* console.log(arrays);
	* // => [[], []]
	*
	* console.log(arrays[0] === arrays[1]);
	* // => false
	*/
	function stubArray() {
		return [];
	}
	module.exports = stubArray;
}));
// ../../node_modules/lodash/_getSymbols.js
var require__getSymbols = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayFilter = require__arrayFilter(), stubArray = require_stubArray();
	/** Built-in value references. */
	var propertyIsEnumerable = Object.prototype.propertyIsEnumerable;
	var nativeGetSymbols = Object.getOwnPropertySymbols;
	module.exports = !nativeGetSymbols ? stubArray : function(object) {
		if (object == null) return [];
		object = Object(object);
		return arrayFilter(nativeGetSymbols(object), function(symbol) {
			return propertyIsEnumerable.call(object, symbol);
		});
	};
}));
// ../../node_modules/lodash/_copySymbols.js
var require__copySymbols = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var copyObject = require__copyObject(), getSymbols = require__getSymbols();
	/**
	* Copies own symbols of `source` to `object`.
	*
	* @private
	* @param {Object} source The object to copy symbols from.
	* @param {Object} [object={}] The object to copy symbols to.
	* @returns {Object} Returns `object`.
	*/
	function copySymbols(source, object) {
		return copyObject(source, getSymbols(source), object);
	}
	module.exports = copySymbols;
}));
// ../../node_modules/lodash/_arrayPush.js
var require__arrayPush = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Appends the elements of `values` to `array`.
	*
	* @private
	* @param {Array} array The array to modify.
	* @param {Array} values The values to append.
	* @returns {Array} Returns `array`.
	*/
	function arrayPush(array, values) {
		var index = -1, length = values.length, offset = array.length;
		while (++index < length) array[offset + index] = values[index];
		return array;
	}
	module.exports = arrayPush;
}));
// ../../node_modules/lodash/_getPrototype.js
var require__getPrototype = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__overArg()(Object.getPrototypeOf, Object);
}));
// ../../node_modules/lodash/_getSymbolsIn.js
var require__getSymbolsIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayPush = require__arrayPush(), getPrototype = require__getPrototype(), getSymbols = require__getSymbols(), stubArray = require_stubArray();
	module.exports = !Object.getOwnPropertySymbols ? stubArray : function(object) {
		var result = [];
		while (object) {
			arrayPush(result, getSymbols(object));
			object = getPrototype(object);
		}
		return result;
	};
}));
// ../../node_modules/lodash/_copySymbolsIn.js
var require__copySymbolsIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var copyObject = require__copyObject(), getSymbolsIn = require__getSymbolsIn();
	/**
	* Copies own and inherited symbols of `source` to `object`.
	*
	* @private
	* @param {Object} source The object to copy symbols from.
	* @param {Object} [object={}] The object to copy symbols to.
	* @returns {Object} Returns `object`.
	*/
	function copySymbolsIn(source, object) {
		return copyObject(source, getSymbolsIn(source), object);
	}
	module.exports = copySymbolsIn;
}));
// ../../node_modules/lodash/_baseGetAllKeys.js
var require__baseGetAllKeys = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayPush = require__arrayPush(), isArray = require_isArray();
	/**
	* The base implementation of `getAllKeys` and `getAllKeysIn` which uses
	* `keysFunc` and `symbolsFunc` to get the enumerable property names and
	* symbols of `object`.
	*
	* @private
	* @param {Object} object The object to query.
	* @param {Function} keysFunc The function to get the keys of `object`.
	* @param {Function} symbolsFunc The function to get the symbols of `object`.
	* @returns {Array} Returns the array of property names and symbols.
	*/
	function baseGetAllKeys(object, keysFunc, symbolsFunc) {
		var result = keysFunc(object);
		return isArray(object) ? result : arrayPush(result, symbolsFunc(object));
	}
	module.exports = baseGetAllKeys;
}));
// ../../node_modules/lodash/_getAllKeys.js
var require__getAllKeys = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGetAllKeys = require__baseGetAllKeys(), getSymbols = require__getSymbols(), keys = require_keys();
	/**
	* Creates an array of own enumerable property names and symbols of `object`.
	*
	* @private
	* @param {Object} object The object to query.
	* @returns {Array} Returns the array of property names and symbols.
	*/
	function getAllKeys(object) {
		return baseGetAllKeys(object, keys, getSymbols);
	}
	module.exports = getAllKeys;
}));
// ../../node_modules/lodash/_getAllKeysIn.js
var require__getAllKeysIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGetAllKeys = require__baseGetAllKeys(), getSymbolsIn = require__getSymbolsIn(), keysIn = require_keysIn();
	/**
	* Creates an array of own and inherited enumerable property names and
	* symbols of `object`.
	*
	* @private
	* @param {Object} object The object to query.
	* @returns {Array} Returns the array of property names and symbols.
	*/
	function getAllKeysIn(object) {
		return baseGetAllKeys(object, keysIn, getSymbolsIn);
	}
	module.exports = getAllKeysIn;
}));
// ../../node_modules/lodash/_DataView.js
var require__DataView = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__getNative()(require__root(), "DataView");
}));
// ../../node_modules/lodash/_Promise.js
var require__Promise = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__getNative()(require__root(), "Promise");
}));
// ../../node_modules/lodash/_Set.js
var require__Set = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__getNative()(require__root(), "Set");
}));
// ../../node_modules/lodash/_WeakMap.js
var require__WeakMap = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__getNative()(require__root(), "WeakMap");
}));
// ../../node_modules/lodash/_getTag.js
var require__getTag = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var DataView = require__DataView(), Map = require__Map(), Promise = require__Promise(), Set = require__Set(), WeakMap = require__WeakMap(), baseGetTag = require__baseGetTag(), toSource = require__toSource();
	/** `Object#toString` result references. */
	var mapTag = "[object Map]", objectTag = "[object Object]", promiseTag = "[object Promise]", setTag = "[object Set]", weakMapTag = "[object WeakMap]";
	var dataViewTag = "[object DataView]";
	/** Used to detect maps, sets, and weakmaps. */
	var dataViewCtorString = toSource(DataView), mapCtorString = toSource(Map), promiseCtorString = toSource(Promise), setCtorString = toSource(Set), weakMapCtorString = toSource(WeakMap);
	/**
	* Gets the `toStringTag` of `value`.
	*
	* @private
	* @param {*} value The value to query.
	* @returns {string} Returns the `toStringTag`.
	*/
	var getTag = baseGetTag;
	if (DataView && getTag(new DataView(/* @__PURE__ */ new ArrayBuffer(1))) != dataViewTag || Map && getTag(new Map()) != mapTag || Promise && getTag(Promise.resolve()) != promiseTag || Set && getTag(new Set()) != setTag || WeakMap && getTag(new WeakMap()) != weakMapTag) getTag = function(value) {
		var result = baseGetTag(value), Ctor = result == objectTag ? value.constructor : void 0, ctorString = Ctor ? toSource(Ctor) : "";
		if (ctorString) switch (ctorString) {
			case dataViewCtorString: return dataViewTag;
			case mapCtorString: return mapTag;
			case promiseCtorString: return promiseTag;
			case setCtorString: return setTag;
			case weakMapCtorString: return weakMapTag;
		}
		return result;
	};
	module.exports = getTag;
}));
// ../../node_modules/lodash/_initCloneArray.js
var require__initCloneArray = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* Initializes an array clone.
	*
	* @private
	* @param {Array} array The array to clone.
	* @returns {Array} Returns the initialized clone.
	*/
	function initCloneArray(array) {
		var length = array.length, result = new array.constructor(length);
		if (length && typeof array[0] == "string" && hasOwnProperty.call(array, "index")) {
			result.index = array.index;
			result.input = array.input;
		}
		return result;
	}
	module.exports = initCloneArray;
}));
// ../../node_modules/lodash/_Uint8Array.js
var require__Uint8Array = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__root().Uint8Array;
}));
// ../../node_modules/lodash/_cloneArrayBuffer.js
var require__cloneArrayBuffer = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Uint8Array = require__Uint8Array();
	/**
	* Creates a clone of `arrayBuffer`.
	*
	* @private
	* @param {ArrayBuffer} arrayBuffer The array buffer to clone.
	* @returns {ArrayBuffer} Returns the cloned array buffer.
	*/
	function cloneArrayBuffer(arrayBuffer) {
		var result = new arrayBuffer.constructor(arrayBuffer.byteLength);
		new Uint8Array(result).set(new Uint8Array(arrayBuffer));
		return result;
	}
	module.exports = cloneArrayBuffer;
}));
// ../../node_modules/lodash/_cloneDataView.js
var require__cloneDataView = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var cloneArrayBuffer = require__cloneArrayBuffer();
	/**
	* Creates a clone of `dataView`.
	*
	* @private
	* @param {Object} dataView The data view to clone.
	* @param {boolean} [isDeep] Specify a deep clone.
	* @returns {Object} Returns the cloned data view.
	*/
	function cloneDataView(dataView, isDeep) {
		var buffer = isDeep ? cloneArrayBuffer(dataView.buffer) : dataView.buffer;
		return new dataView.constructor(buffer, dataView.byteOffset, dataView.byteLength);
	}
	module.exports = cloneDataView;
}));
// ../../node_modules/lodash/_cloneRegExp.js
var require__cloneRegExp = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used to match `RegExp` flags from their coerced string values. */
	var reFlags = /\w*$/;
	/**
	* Creates a clone of `regexp`.
	*
	* @private
	* @param {Object} regexp The regexp to clone.
	* @returns {Object} Returns the cloned regexp.
	*/
	function cloneRegExp(regexp) {
		var result = new regexp.constructor(regexp.source, reFlags.exec(regexp));
		result.lastIndex = regexp.lastIndex;
		return result;
	}
	module.exports = cloneRegExp;
}));
// ../../node_modules/lodash/_cloneSymbol.js
var require__cloneSymbol = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Symbol = require__Symbol();
	/** Used to convert symbols to primitives and strings. */
	var symbolProto = Symbol ? Symbol.prototype : void 0, symbolValueOf = symbolProto ? symbolProto.valueOf : void 0;
	/**
	* Creates a clone of the `symbol` object.
	*
	* @private
	* @param {Object} symbol The symbol object to clone.
	* @returns {Object} Returns the cloned symbol object.
	*/
	function cloneSymbol(symbol) {
		return symbolValueOf ? Object(symbolValueOf.call(symbol)) : {};
	}
	module.exports = cloneSymbol;
}));
// ../../node_modules/lodash/_cloneTypedArray.js
var require__cloneTypedArray = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var cloneArrayBuffer = require__cloneArrayBuffer();
	/**
	* Creates a clone of `typedArray`.
	*
	* @private
	* @param {Object} typedArray The typed array to clone.
	* @param {boolean} [isDeep] Specify a deep clone.
	* @returns {Object} Returns the cloned typed array.
	*/
	function cloneTypedArray(typedArray, isDeep) {
		var buffer = isDeep ? cloneArrayBuffer(typedArray.buffer) : typedArray.buffer;
		return new typedArray.constructor(buffer, typedArray.byteOffset, typedArray.length);
	}
	module.exports = cloneTypedArray;
}));
// ../../node_modules/lodash/_initCloneByTag.js
var require__initCloneByTag = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var cloneArrayBuffer = require__cloneArrayBuffer(), cloneDataView = require__cloneDataView(), cloneRegExp = require__cloneRegExp(), cloneSymbol = require__cloneSymbol(), cloneTypedArray = require__cloneTypedArray();
	/** `Object#toString` result references. */
	var boolTag = "[object Boolean]", dateTag = "[object Date]", mapTag = "[object Map]", numberTag = "[object Number]", regexpTag = "[object RegExp]", setTag = "[object Set]", stringTag = "[object String]", symbolTag = "[object Symbol]";
	var arrayBufferTag = "[object ArrayBuffer]", dataViewTag = "[object DataView]", float32Tag = "[object Float32Array]", float64Tag = "[object Float64Array]", int8Tag = "[object Int8Array]", int16Tag = "[object Int16Array]", int32Tag = "[object Int32Array]", uint8Tag = "[object Uint8Array]", uint8ClampedTag = "[object Uint8ClampedArray]", uint16Tag = "[object Uint16Array]", uint32Tag = "[object Uint32Array]";
	/**
	* Initializes an object clone based on its `toStringTag`.
	*
	* **Note:** This function only supports cloning values with tags of
	* `Boolean`, `Date`, `Error`, `Map`, `Number`, `RegExp`, `Set`, or `String`.
	*
	* @private
	* @param {Object} object The object to clone.
	* @param {string} tag The `toStringTag` of the object to clone.
	* @param {boolean} [isDeep] Specify a deep clone.
	* @returns {Object} Returns the initialized clone.
	*/
	function initCloneByTag(object, tag, isDeep) {
		var Ctor = object.constructor;
		switch (tag) {
			case arrayBufferTag: return cloneArrayBuffer(object);
			case boolTag:
			case dateTag: return new Ctor(+object);
			case dataViewTag: return cloneDataView(object, isDeep);
			case float32Tag:
			case float64Tag:
			case int8Tag:
			case int16Tag:
			case int32Tag:
			case uint8Tag:
			case uint8ClampedTag:
			case uint16Tag:
			case uint32Tag: return cloneTypedArray(object, isDeep);
			case mapTag: return new Ctor();
			case numberTag:
			case stringTag: return new Ctor(object);
			case regexpTag: return cloneRegExp(object);
			case setTag: return new Ctor();
			case symbolTag: return cloneSymbol(object);
		}
	}
	module.exports = initCloneByTag;
}));
// ../../node_modules/lodash/_baseCreate.js
var require__baseCreate = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isObject = require_isObject();
	/** Built-in value references. */
	var objectCreate = Object.create;
	module.exports = function() {
		function object() {}
		return function(proto) {
			if (!isObject(proto)) return {};
			if (objectCreate) return objectCreate(proto);
			object.prototype = proto;
			var result = new object();
			object.prototype = void 0;
			return result;
		};
	}();
}));
// ../../node_modules/lodash/_initCloneObject.js
var require__initCloneObject = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseCreate = require__baseCreate(), getPrototype = require__getPrototype(), isPrototype = require__isPrototype();
	/**
	* Initializes an object clone.
	*
	* @private
	* @param {Object} object The object to clone.
	* @returns {Object} Returns the initialized clone.
	*/
	function initCloneObject(object) {
		return typeof object.constructor == "function" && !isPrototype(object) ? baseCreate(getPrototype(object)) : {};
	}
	module.exports = initCloneObject;
}));
// ../../node_modules/lodash/_baseIsMap.js
var require__baseIsMap = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var getTag = require__getTag(), isObjectLike = require_isObjectLike();
	/** `Object#toString` result references. */
	var mapTag = "[object Map]";
	/**
	* The base implementation of `_.isMap` without Node.js optimizations.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a map, else `false`.
	*/
	function baseIsMap(value) {
		return isObjectLike(value) && getTag(value) == mapTag;
	}
	module.exports = baseIsMap;
}));
// ../../node_modules/lodash/isMap.js
var require_isMap = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIsMap = require__baseIsMap(), baseUnary = require__baseUnary(), nodeUtil = require__nodeUtil();
	var nodeIsMap = nodeUtil && nodeUtil.isMap;
	module.exports = nodeIsMap ? baseUnary(nodeIsMap) : baseIsMap;
}));
// ../../node_modules/lodash/_baseIsSet.js
var require__baseIsSet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var getTag = require__getTag(), isObjectLike = require_isObjectLike();
	/** `Object#toString` result references. */
	var setTag = "[object Set]";
	/**
	* The base implementation of `_.isSet` without Node.js optimizations.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a set, else `false`.
	*/
	function baseIsSet(value) {
		return isObjectLike(value) && getTag(value) == setTag;
	}
	module.exports = baseIsSet;
}));
// ../../node_modules/lodash/isSet.js
var require_isSet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIsSet = require__baseIsSet(), baseUnary = require__baseUnary(), nodeUtil = require__nodeUtil();
	var nodeIsSet = nodeUtil && nodeUtil.isSet;
	module.exports = nodeIsSet ? baseUnary(nodeIsSet) : baseIsSet;
}));
// ../../node_modules/lodash/_baseClone.js
var require__baseClone = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Stack = require__Stack(), arrayEach = require__arrayEach(), assignValue = require__assignValue(), baseAssign = require__baseAssign(), baseAssignIn = require__baseAssignIn(), cloneBuffer = require__cloneBuffer(), copyArray = require__copyArray(), copySymbols = require__copySymbols(), copySymbolsIn = require__copySymbolsIn(), getAllKeys = require__getAllKeys(), getAllKeysIn = require__getAllKeysIn(), getTag = require__getTag(), initCloneArray = require__initCloneArray(), initCloneByTag = require__initCloneByTag(), initCloneObject = require__initCloneObject(), isArray = require_isArray(), isBuffer = require_isBuffer(), isMap = require_isMap(), isObject = require_isObject(), isSet = require_isSet(), keys = require_keys(), keysIn = require_keysIn();
	/** Used to compose bitmasks for cloning. */
	var CLONE_DEEP_FLAG = 1, CLONE_FLAT_FLAG = 2, CLONE_SYMBOLS_FLAG = 4;
	/** `Object#toString` result references. */
	var argsTag = "[object Arguments]", arrayTag = "[object Array]", boolTag = "[object Boolean]", dateTag = "[object Date]", errorTag = "[object Error]", funcTag = "[object Function]", genTag = "[object GeneratorFunction]", mapTag = "[object Map]", numberTag = "[object Number]", objectTag = "[object Object]", regexpTag = "[object RegExp]", setTag = "[object Set]", stringTag = "[object String]", symbolTag = "[object Symbol]", weakMapTag = "[object WeakMap]";
	var arrayBufferTag = "[object ArrayBuffer]", dataViewTag = "[object DataView]", float32Tag = "[object Float32Array]", float64Tag = "[object Float64Array]", int8Tag = "[object Int8Array]", int16Tag = "[object Int16Array]", int32Tag = "[object Int32Array]", uint8Tag = "[object Uint8Array]", uint8ClampedTag = "[object Uint8ClampedArray]", uint16Tag = "[object Uint16Array]", uint32Tag = "[object Uint32Array]";
	/** Used to identify `toStringTag` values supported by `_.clone`. */
	var cloneableTags = {};
	cloneableTags[argsTag] = cloneableTags[arrayTag] = cloneableTags[arrayBufferTag] = cloneableTags[dataViewTag] = cloneableTags[boolTag] = cloneableTags[dateTag] = cloneableTags[float32Tag] = cloneableTags[float64Tag] = cloneableTags[int8Tag] = cloneableTags[int16Tag] = cloneableTags[int32Tag] = cloneableTags[mapTag] = cloneableTags[numberTag] = cloneableTags[objectTag] = cloneableTags[regexpTag] = cloneableTags[setTag] = cloneableTags[stringTag] = cloneableTags[symbolTag] = cloneableTags[uint8Tag] = cloneableTags[uint8ClampedTag] = cloneableTags[uint16Tag] = cloneableTags[uint32Tag] = true;
	cloneableTags[errorTag] = cloneableTags[funcTag] = cloneableTags[weakMapTag] = false;
	/**
	* The base implementation of `_.clone` and `_.cloneDeep` which tracks
	* traversed objects.
	*
	* @private
	* @param {*} value The value to clone.
	* @param {boolean} bitmask The bitmask flags.
	*  1 - Deep clone
	*  2 - Flatten inherited properties
	*  4 - Clone symbols
	* @param {Function} [customizer] The function to customize cloning.
	* @param {string} [key] The key of `value`.
	* @param {Object} [object] The parent object of `value`.
	* @param {Object} [stack] Tracks traversed objects and their clone counterparts.
	* @returns {*} Returns the cloned value.
	*/
	function baseClone(value, bitmask, customizer, key, object, stack) {
		var result, isDeep = bitmask & CLONE_DEEP_FLAG, isFlat = bitmask & CLONE_FLAT_FLAG, isFull = bitmask & CLONE_SYMBOLS_FLAG;
		if (customizer) result = object ? customizer(value, key, object, stack) : customizer(value);
		if (result !== void 0) return result;
		if (!isObject(value)) return value;
		var isArr = isArray(value);
		if (isArr) {
			result = initCloneArray(value);
			if (!isDeep) return copyArray(value, result);
		} else {
			var tag = getTag(value), isFunc = tag == funcTag || tag == genTag;
			if (isBuffer(value)) return cloneBuffer(value, isDeep);
			if (tag == objectTag || tag == argsTag || isFunc && !object) {
				result = isFlat || isFunc ? {} : initCloneObject(value);
				if (!isDeep) return isFlat ? copySymbolsIn(value, baseAssignIn(result, value)) : copySymbols(value, baseAssign(result, value));
			} else {
				if (!cloneableTags[tag]) return object ? value : {};
				result = initCloneByTag(value, tag, isDeep);
			}
		}
		stack || (stack = new Stack());
		var stacked = stack.get(value);
		if (stacked) return stacked;
		stack.set(value, result);
		if (isSet(value)) value.forEach(function(subValue) {
			result.add(baseClone(subValue, bitmask, customizer, subValue, value, stack));
		});
		else if (isMap(value)) value.forEach(function(subValue, key) {
			result.set(key, baseClone(subValue, bitmask, customizer, key, value, stack));
		});
		var props = isArr ? void 0 : (isFull ? isFlat ? getAllKeysIn : getAllKeys : isFlat ? keysIn : keys)(value);
		arrayEach(props || value, function(subValue, key) {
			if (props) {
				key = subValue;
				subValue = value[key];
			}
			assignValue(result, key, baseClone(subValue, bitmask, customizer, key, value, stack));
		});
		return result;
	}
	module.exports = baseClone;
}));
// ../../node_modules/lodash/clone.js
var require_clone = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseClone = require__baseClone();
	/** Used to compose bitmasks for cloning. */
	var CLONE_SYMBOLS_FLAG = 4;
	/**
	* Creates a shallow clone of `value`.
	*
	* **Note:** This method is loosely based on the
	* [structured clone algorithm](https://mdn.io/Structured_clone_algorithm)
	* and supports cloning arrays, array buffers, booleans, date objects, maps,
	* numbers, `Object` objects, regexes, sets, strings, symbols, and typed
	* arrays. The own enumerable properties of `arguments` objects are cloned
	* as plain objects. An empty object is returned for uncloneable values such
	* as error objects, functions, DOM nodes, and WeakMaps.
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Lang
	* @param {*} value The value to clone.
	* @returns {*} Returns the cloned value.
	* @see _.cloneDeep
	* @example
	*
	* var objects = [{ 'a': 1 }, { 'b': 2 }];
	*
	* var shallow = _.clone(objects);
	* console.log(shallow[0] === objects[0]);
	* // => true
	*/
	function clone(value) {
		return baseClone(value, CLONE_SYMBOLS_FLAG);
	}
	module.exports = clone;
}));
// ../../node_modules/lodash/constant.js
var require_constant = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Creates a function that returns `value`.
	*
	* @static
	* @memberOf _
	* @since 2.4.0
	* @category Util
	* @param {*} value The value to return from the new function.
	* @returns {Function} Returns the new constant function.
	* @example
	*
	* var objects = _.times(2, _.constant({ 'a': 1 }));
	*
	* console.log(objects);
	* // => [{ 'a': 1 }, { 'a': 1 }]
	*
	* console.log(objects[0] === objects[1]);
	* // => true
	*/
	function constant(value) {
		return function() {
			return value;
		};
	}
	module.exports = constant;
}));
// ../../node_modules/lodash/_createBaseFor.js
var require__createBaseFor = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Creates a base function for methods like `_.forIn` and `_.forOwn`.
	*
	* @private
	* @param {boolean} [fromRight] Specify iterating from right to left.
	* @returns {Function} Returns the new base function.
	*/
	function createBaseFor(fromRight) {
		return function(object, iteratee, keysFunc) {
			var index = -1, iterable = Object(object), props = keysFunc(object), length = props.length;
			while (length--) {
				var key = props[fromRight ? length : ++index];
				if (iteratee(iterable[key], key, iterable) === false) break;
			}
			return object;
		};
	}
	module.exports = createBaseFor;
}));
// ../../node_modules/lodash/_baseFor.js
var require__baseFor = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__createBaseFor()();
}));
// ../../node_modules/lodash/_baseForOwn.js
var require__baseForOwn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseFor = require__baseFor(), keys = require_keys();
	/**
	* The base implementation of `_.forOwn` without support for iteratee shorthands.
	*
	* @private
	* @param {Object} object The object to iterate over.
	* @param {Function} iteratee The function invoked per iteration.
	* @returns {Object} Returns `object`.
	*/
	function baseForOwn(object, iteratee) {
		return object && baseFor(object, iteratee, keys);
	}
	module.exports = baseForOwn;
}));
// ../../node_modules/lodash/_createBaseEach.js
var require__createBaseEach = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isArrayLike = require_isArrayLike();
	/**
	* Creates a `baseEach` or `baseEachRight` function.
	*
	* @private
	* @param {Function} eachFunc The function to iterate over a collection.
	* @param {boolean} [fromRight] Specify iterating from right to left.
	* @returns {Function} Returns the new base function.
	*/
	function createBaseEach(eachFunc, fromRight) {
		return function(collection, iteratee) {
			if (collection == null) return collection;
			if (!isArrayLike(collection)) return eachFunc(collection, iteratee);
			var length = collection.length, index = fromRight ? length : -1, iterable = Object(collection);
			while (fromRight ? index-- : ++index < length) if (iteratee(iterable[index], index, iterable) === false) break;
			return collection;
		};
	}
	module.exports = createBaseEach;
}));
// ../../node_modules/lodash/_baseEach.js
var require__baseEach = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseForOwn = require__baseForOwn();
	module.exports = require__createBaseEach()(baseForOwn);
}));
// ../../node_modules/lodash/identity.js
var require_identity = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* This method returns the first argument it receives.
	*
	* @static
	* @since 0.1.0
	* @memberOf _
	* @category Util
	* @param {*} value Any value.
	* @returns {*} Returns `value`.
	* @example
	*
	* var object = { 'a': 1 };
	*
	* console.log(_.identity(object) === object);
	* // => true
	*/
	function identity(value) {
		return value;
	}
	module.exports = identity;
}));
// ../../node_modules/lodash/_castFunction.js
var require__castFunction = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var identity = require_identity();
	/**
	* Casts `value` to `identity` if it's not a function.
	*
	* @private
	* @param {*} value The value to inspect.
	* @returns {Function} Returns cast function.
	*/
	function castFunction(value) {
		return typeof value == "function" ? value : identity;
	}
	module.exports = castFunction;
}));
// ../../node_modules/lodash/forEach.js
var require_forEach = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayEach = require__arrayEach(), baseEach = require__baseEach(), castFunction = require__castFunction(), isArray = require_isArray();
	/**
	* Iterates over elements of `collection` and invokes `iteratee` for each element.
	* The iteratee is invoked with three arguments: (value, index|key, collection).
	* Iteratee functions may exit iteration early by explicitly returning `false`.
	*
	* **Note:** As with other "Collections" methods, objects with a "length"
	* property are iterated like arrays. To avoid this behavior use `_.forIn`
	* or `_.forOwn` for object iteration.
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @alias each
	* @category Collection
	* @param {Array|Object} collection The collection to iterate over.
	* @param {Function} [iteratee=_.identity] The function invoked per iteration.
	* @returns {Array|Object} Returns `collection`.
	* @see _.forEachRight
	* @example
	*
	* _.forEach([1, 2], function(value) {
	*   console.log(value);
	* });
	* // => Logs `1` then `2`.
	*
	* _.forEach({ 'a': 1, 'b': 2 }, function(value, key) {
	*   console.log(key);
	* });
	* // => Logs 'a' then 'b' (iteration order is not guaranteed).
	*/
	function forEach(collection, iteratee) {
		return (isArray(collection) ? arrayEach : baseEach)(collection, castFunction(iteratee));
	}
	module.exports = forEach;
}));
// ../../node_modules/lodash/each.js
var require_each = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require_forEach();
}));
// ../../node_modules/lodash/_baseFilter.js
var require__baseFilter = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseEach = require__baseEach();
	/**
	* The base implementation of `_.filter` without support for iteratee shorthands.
	*
	* @private
	* @param {Array|Object} collection The collection to iterate over.
	* @param {Function} predicate The function invoked per iteration.
	* @returns {Array} Returns the new filtered array.
	*/
	function baseFilter(collection, predicate) {
		var result = [];
		baseEach(collection, function(value, index, collection) {
			if (predicate(value, index, collection)) result.push(value);
		});
		return result;
	}
	module.exports = baseFilter;
}));
// ../../node_modules/lodash/_setCacheAdd.js
var require__setCacheAdd = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used to stand-in for `undefined` hash values. */
	var HASH_UNDEFINED = "__lodash_hash_undefined__";
	/**
	* Adds `value` to the array cache.
	*
	* @private
	* @name add
	* @memberOf SetCache
	* @alias push
	* @param {*} value The value to cache.
	* @returns {Object} Returns the cache instance.
	*/
	function setCacheAdd(value) {
		this.__data__.set(value, HASH_UNDEFINED);
		return this;
	}
	module.exports = setCacheAdd;
}));
// ../../node_modules/lodash/_setCacheHas.js
var require__setCacheHas = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Checks if `value` is in the array cache.
	*
	* @private
	* @name has
	* @memberOf SetCache
	* @param {*} value The value to search for.
	* @returns {boolean} Returns `true` if `value` is found, else `false`.
	*/
	function setCacheHas(value) {
		return this.__data__.has(value);
	}
	module.exports = setCacheHas;
}));
// ../../node_modules/lodash/_SetCache.js
var require__SetCache = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var MapCache = require__MapCache(), setCacheAdd = require__setCacheAdd(), setCacheHas = require__setCacheHas();
	/**
	*
	* Creates an array cache object to store unique values.
	*
	* @private
	* @constructor
	* @param {Array} [values] The values to cache.
	*/
	function SetCache(values) {
		var index = -1, length = values == null ? 0 : values.length;
		this.__data__ = new MapCache();
		while (++index < length) this.add(values[index]);
	}
	SetCache.prototype.add = SetCache.prototype.push = setCacheAdd;
	SetCache.prototype.has = setCacheHas;
	module.exports = SetCache;
}));
// ../../node_modules/lodash/_arraySome.js
var require__arraySome = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* A specialized version of `_.some` for arrays without support for iteratee
	* shorthands.
	*
	* @private
	* @param {Array} [array] The array to iterate over.
	* @param {Function} predicate The function invoked per iteration.
	* @returns {boolean} Returns `true` if any element passes the predicate check,
	*  else `false`.
	*/
	function arraySome(array, predicate) {
		var index = -1, length = array == null ? 0 : array.length;
		while (++index < length) if (predicate(array[index], index, array)) return true;
		return false;
	}
	module.exports = arraySome;
}));
// ../../node_modules/lodash/_cacheHas.js
var require__cacheHas = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Checks if a `cache` value for `key` exists.
	*
	* @private
	* @param {Object} cache The cache to query.
	* @param {string} key The key of the entry to check.
	* @returns {boolean} Returns `true` if an entry for `key` exists, else `false`.
	*/
	function cacheHas(cache, key) {
		return cache.has(key);
	}
	module.exports = cacheHas;
}));
// ../../node_modules/lodash/_equalArrays.js
var require__equalArrays = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var SetCache = require__SetCache(), arraySome = require__arraySome(), cacheHas = require__cacheHas();
	/** Used to compose bitmasks for value comparisons. */
	var COMPARE_PARTIAL_FLAG = 1, COMPARE_UNORDERED_FLAG = 2;
	/**
	* A specialized version of `baseIsEqualDeep` for arrays with support for
	* partial deep comparisons.
	*
	* @private
	* @param {Array} array The array to compare.
	* @param {Array} other The other array to compare.
	* @param {number} bitmask The bitmask flags. See `baseIsEqual` for more details.
	* @param {Function} customizer The function to customize comparisons.
	* @param {Function} equalFunc The function to determine equivalents of values.
	* @param {Object} stack Tracks traversed `array` and `other` objects.
	* @returns {boolean} Returns `true` if the arrays are equivalent, else `false`.
	*/
	function equalArrays(array, other, bitmask, customizer, equalFunc, stack) {
		var isPartial = bitmask & COMPARE_PARTIAL_FLAG, arrLength = array.length, othLength = other.length;
		if (arrLength != othLength && !(isPartial && othLength > arrLength)) return false;
		var arrStacked = stack.get(array);
		var othStacked = stack.get(other);
		if (arrStacked && othStacked) return arrStacked == other && othStacked == array;
		var index = -1, result = true, seen = bitmask & COMPARE_UNORDERED_FLAG ? new SetCache() : void 0;
		stack.set(array, other);
		stack.set(other, array);
		while (++index < arrLength) {
			var arrValue = array[index], othValue = other[index];
			if (customizer) var compared = isPartial ? customizer(othValue, arrValue, index, other, array, stack) : customizer(arrValue, othValue, index, array, other, stack);
			if (compared !== void 0) {
				if (compared) continue;
				result = false;
				break;
			}
			if (seen) {
				if (!arraySome(other, function(othValue, othIndex) {
					if (!cacheHas(seen, othIndex) && (arrValue === othValue || equalFunc(arrValue, othValue, bitmask, customizer, stack))) return seen.push(othIndex);
				})) {
					result = false;
					break;
				}
			} else if (!(arrValue === othValue || equalFunc(arrValue, othValue, bitmask, customizer, stack))) {
				result = false;
				break;
			}
		}
		stack["delete"](array);
		stack["delete"](other);
		return result;
	}
	module.exports = equalArrays;
}));
// ../../node_modules/lodash/_mapToArray.js
var require__mapToArray = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Converts `map` to its key-value pairs.
	*
	* @private
	* @param {Object} map The map to convert.
	* @returns {Array} Returns the key-value pairs.
	*/
	function mapToArray(map) {
		var index = -1, result = Array(map.size);
		map.forEach(function(value, key) {
			result[++index] = [key, value];
		});
		return result;
	}
	module.exports = mapToArray;
}));
// ../../node_modules/lodash/_setToArray.js
var require__setToArray = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Converts `set` to an array of its values.
	*
	* @private
	* @param {Object} set The set to convert.
	* @returns {Array} Returns the values.
	*/
	function setToArray(set) {
		var index = -1, result = Array(set.size);
		set.forEach(function(value) {
			result[++index] = value;
		});
		return result;
	}
	module.exports = setToArray;
}));
// ../../node_modules/lodash/_equalByTag.js
var require__equalByTag = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Symbol = require__Symbol(), Uint8Array = require__Uint8Array(), eq = require_eq(), equalArrays = require__equalArrays(), mapToArray = require__mapToArray(), setToArray = require__setToArray();
	/** Used to compose bitmasks for value comparisons. */
	var COMPARE_PARTIAL_FLAG = 1, COMPARE_UNORDERED_FLAG = 2;
	/** `Object#toString` result references. */
	var boolTag = "[object Boolean]", dateTag = "[object Date]", errorTag = "[object Error]", mapTag = "[object Map]", numberTag = "[object Number]", regexpTag = "[object RegExp]", setTag = "[object Set]", stringTag = "[object String]", symbolTag = "[object Symbol]";
	var arrayBufferTag = "[object ArrayBuffer]", dataViewTag = "[object DataView]";
	/** Used to convert symbols to primitives and strings. */
	var symbolProto = Symbol ? Symbol.prototype : void 0, symbolValueOf = symbolProto ? symbolProto.valueOf : void 0;
	/**
	* A specialized version of `baseIsEqualDeep` for comparing objects of
	* the same `toStringTag`.
	*
	* **Note:** This function only supports comparing values with tags of
	* `Boolean`, `Date`, `Error`, `Number`, `RegExp`, or `String`.
	*
	* @private
	* @param {Object} object The object to compare.
	* @param {Object} other The other object to compare.
	* @param {string} tag The `toStringTag` of the objects to compare.
	* @param {number} bitmask The bitmask flags. See `baseIsEqual` for more details.
	* @param {Function} customizer The function to customize comparisons.
	* @param {Function} equalFunc The function to determine equivalents of values.
	* @param {Object} stack Tracks traversed `object` and `other` objects.
	* @returns {boolean} Returns `true` if the objects are equivalent, else `false`.
	*/
	function equalByTag(object, other, tag, bitmask, customizer, equalFunc, stack) {
		switch (tag) {
			case dataViewTag:
				if (object.byteLength != other.byteLength || object.byteOffset != other.byteOffset) return false;
				object = object.buffer;
				other = other.buffer;
			case arrayBufferTag:
				if (object.byteLength != other.byteLength || !equalFunc(new Uint8Array(object), new Uint8Array(other))) return false;
				return true;
			case boolTag:
			case dateTag:
			case numberTag: return eq(+object, +other);
			case errorTag: return object.name == other.name && object.message == other.message;
			case regexpTag:
			case stringTag: return object == other + "";
			case mapTag: var convert = mapToArray;
			case setTag:
				var isPartial = bitmask & COMPARE_PARTIAL_FLAG;
				convert || (convert = setToArray);
				if (object.size != other.size && !isPartial) return false;
				var stacked = stack.get(object);
				if (stacked) return stacked == other;
				bitmask |= COMPARE_UNORDERED_FLAG;
				stack.set(object, other);
				var result = equalArrays(convert(object), convert(other), bitmask, customizer, equalFunc, stack);
				stack["delete"](object);
				return result;
			case symbolTag: if (symbolValueOf) return symbolValueOf.call(object) == symbolValueOf.call(other);
		}
		return false;
	}
	module.exports = equalByTag;
}));
// ../../node_modules/lodash/_equalObjects.js
var require__equalObjects = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var getAllKeys = require__getAllKeys();
	/** Used to compose bitmasks for value comparisons. */
	var COMPARE_PARTIAL_FLAG = 1;
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* A specialized version of `baseIsEqualDeep` for objects with support for
	* partial deep comparisons.
	*
	* @private
	* @param {Object} object The object to compare.
	* @param {Object} other The other object to compare.
	* @param {number} bitmask The bitmask flags. See `baseIsEqual` for more details.
	* @param {Function} customizer The function to customize comparisons.
	* @param {Function} equalFunc The function to determine equivalents of values.
	* @param {Object} stack Tracks traversed `object` and `other` objects.
	* @returns {boolean} Returns `true` if the objects are equivalent, else `false`.
	*/
	function equalObjects(object, other, bitmask, customizer, equalFunc, stack) {
		var isPartial = bitmask & COMPARE_PARTIAL_FLAG, objProps = getAllKeys(object), objLength = objProps.length;
		if (objLength != getAllKeys(other).length && !isPartial) return false;
		var index = objLength;
		while (index--) {
			var key = objProps[index];
			if (!(isPartial ? key in other : hasOwnProperty.call(other, key))) return false;
		}
		var objStacked = stack.get(object);
		var othStacked = stack.get(other);
		if (objStacked && othStacked) return objStacked == other && othStacked == object;
		var result = true;
		stack.set(object, other);
		stack.set(other, object);
		var skipCtor = isPartial;
		while (++index < objLength) {
			key = objProps[index];
			var objValue = object[key], othValue = other[key];
			if (customizer) var compared = isPartial ? customizer(othValue, objValue, key, other, object, stack) : customizer(objValue, othValue, key, object, other, stack);
			if (!(compared === void 0 ? objValue === othValue || equalFunc(objValue, othValue, bitmask, customizer, stack) : compared)) {
				result = false;
				break;
			}
			skipCtor || (skipCtor = key == "constructor");
		}
		if (result && !skipCtor) {
			var objCtor = object.constructor, othCtor = other.constructor;
			if (objCtor != othCtor && "constructor" in object && "constructor" in other && !(typeof objCtor == "function" && objCtor instanceof objCtor && typeof othCtor == "function" && othCtor instanceof othCtor)) result = false;
		}
		stack["delete"](object);
		stack["delete"](other);
		return result;
	}
	module.exports = equalObjects;
}));
// ../../node_modules/lodash/_baseIsEqualDeep.js
var require__baseIsEqualDeep = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Stack = require__Stack(), equalArrays = require__equalArrays(), equalByTag = require__equalByTag(), equalObjects = require__equalObjects(), getTag = require__getTag(), isArray = require_isArray(), isBuffer = require_isBuffer(), isTypedArray = require_isTypedArray();
	/** Used to compose bitmasks for value comparisons. */
	var COMPARE_PARTIAL_FLAG = 1;
	/** `Object#toString` result references. */
	var argsTag = "[object Arguments]", arrayTag = "[object Array]", objectTag = "[object Object]";
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* A specialized version of `baseIsEqual` for arrays and objects which performs
	* deep comparisons and tracks traversed objects enabling objects with circular
	* references to be compared.
	*
	* @private
	* @param {Object} object The object to compare.
	* @param {Object} other The other object to compare.
	* @param {number} bitmask The bitmask flags. See `baseIsEqual` for more details.
	* @param {Function} customizer The function to customize comparisons.
	* @param {Function} equalFunc The function to determine equivalents of values.
	* @param {Object} [stack] Tracks traversed `object` and `other` objects.
	* @returns {boolean} Returns `true` if the objects are equivalent, else `false`.
	*/
	function baseIsEqualDeep(object, other, bitmask, customizer, equalFunc, stack) {
		var objIsArr = isArray(object), othIsArr = isArray(other), objTag = objIsArr ? arrayTag : getTag(object), othTag = othIsArr ? arrayTag : getTag(other);
		objTag = objTag == argsTag ? objectTag : objTag;
		othTag = othTag == argsTag ? objectTag : othTag;
		var objIsObj = objTag == objectTag, othIsObj = othTag == objectTag, isSameTag = objTag == othTag;
		if (isSameTag && isBuffer(object)) {
			if (!isBuffer(other)) return false;
			objIsArr = true;
			objIsObj = false;
		}
		if (isSameTag && !objIsObj) {
			stack || (stack = new Stack());
			return objIsArr || isTypedArray(object) ? equalArrays(object, other, bitmask, customizer, equalFunc, stack) : equalByTag(object, other, objTag, bitmask, customizer, equalFunc, stack);
		}
		if (!(bitmask & COMPARE_PARTIAL_FLAG)) {
			var objIsWrapped = objIsObj && hasOwnProperty.call(object, "__wrapped__"), othIsWrapped = othIsObj && hasOwnProperty.call(other, "__wrapped__");
			if (objIsWrapped || othIsWrapped) {
				var objUnwrapped = objIsWrapped ? object.value() : object, othUnwrapped = othIsWrapped ? other.value() : other;
				stack || (stack = new Stack());
				return equalFunc(objUnwrapped, othUnwrapped, bitmask, customizer, stack);
			}
		}
		if (!isSameTag) return false;
		stack || (stack = new Stack());
		return equalObjects(object, other, bitmask, customizer, equalFunc, stack);
	}
	module.exports = baseIsEqualDeep;
}));
// ../../node_modules/lodash/_baseIsEqual.js
var require__baseIsEqual = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIsEqualDeep = require__baseIsEqualDeep(), isObjectLike = require_isObjectLike();
	/**
	* The base implementation of `_.isEqual` which supports partial comparisons
	* and tracks traversed objects.
	*
	* @private
	* @param {*} value The value to compare.
	* @param {*} other The other value to compare.
	* @param {boolean} bitmask The bitmask flags.
	*  1 - Unordered comparison
	*  2 - Partial comparison
	* @param {Function} [customizer] The function to customize comparisons.
	* @param {Object} [stack] Tracks traversed `value` and `other` objects.
	* @returns {boolean} Returns `true` if the values are equivalent, else `false`.
	*/
	function baseIsEqual(value, other, bitmask, customizer, stack) {
		if (value === other) return true;
		if (value == null || other == null || !isObjectLike(value) && !isObjectLike(other)) return value !== value && other !== other;
		return baseIsEqualDeep(value, other, bitmask, customizer, baseIsEqual, stack);
	}
	module.exports = baseIsEqual;
}));
// ../../node_modules/lodash/_baseIsMatch.js
var require__baseIsMatch = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Stack = require__Stack(), baseIsEqual = require__baseIsEqual();
	/**
	* The base implementation of `_.isMatch` without support for iteratee shorthands.
	*
	* @private
	* @param {Object} object The object to inspect.
	* @param {Object} source The object of property values to match.
	* @param {Array} matchData The property names, values, and compare flags to match.
	* @param {Function} [customizer] The function to customize comparisons.
	* @returns {boolean} Returns `true` if `object` is a match, else `false`.
	*/
	function baseIsMatch(object, source, matchData, customizer) {
		var index = matchData.length, length = index, noCustomizer = !customizer;
		if (object == null) return !length;
		object = Object(object);
		while (index--) {
			var data = matchData[index];
			if (noCustomizer && data[2] ? data[1] !== object[data[0]] : !(data[0] in object)) return false;
		}
		while (++index < length) {
			data = matchData[index];
			var key = data[0], objValue = object[key], srcValue = data[1];
			if (noCustomizer && data[2]) {
				if (objValue === void 0 && !(key in object)) return false;
			} else {
				var stack = new Stack();
				if (customizer) var result = customizer(objValue, srcValue, key, object, source, stack);
				if (!(result === void 0 ? baseIsEqual(srcValue, objValue, 3, customizer, stack) : result)) return false;
			}
		}
		return true;
	}
	module.exports = baseIsMatch;
}));
// ../../node_modules/lodash/_isStrictComparable.js
var require__isStrictComparable = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isObject = require_isObject();
	/**
	* Checks if `value` is suitable for strict equality comparisons, i.e. `===`.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` if suitable for strict
	*  equality comparisons, else `false`.
	*/
	function isStrictComparable(value) {
		return value === value && !isObject(value);
	}
	module.exports = isStrictComparable;
}));
// ../../node_modules/lodash/_getMatchData.js
var require__getMatchData = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isStrictComparable = require__isStrictComparable(), keys = require_keys();
	/**
	* Gets the property names, values, and compare flags of `object`.
	*
	* @private
	* @param {Object} object The object to query.
	* @returns {Array} Returns the match data of `object`.
	*/
	function getMatchData(object) {
		var result = keys(object), length = result.length;
		while (length--) {
			var key = result[length], value = object[key];
			result[length] = [
				key,
				value,
				isStrictComparable(value)
			];
		}
		return result;
	}
	module.exports = getMatchData;
}));
// ../../node_modules/lodash/_matchesStrictComparable.js
var require__matchesStrictComparable = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* A specialized version of `matchesProperty` for source values suitable
	* for strict equality comparisons, i.e. `===`.
	*
	* @private
	* @param {string} key The key of the property to get.
	* @param {*} srcValue The value to match.
	* @returns {Function} Returns the new spec function.
	*/
	function matchesStrictComparable(key, srcValue) {
		return function(object) {
			if (object == null) return false;
			return object[key] === srcValue && (srcValue !== void 0 || key in Object(object));
		};
	}
	module.exports = matchesStrictComparable;
}));
// ../../node_modules/lodash/_baseMatches.js
var require__baseMatches = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIsMatch = require__baseIsMatch(), getMatchData = require__getMatchData(), matchesStrictComparable = require__matchesStrictComparable();
	/**
	* The base implementation of `_.matches` which doesn't clone `source`.
	*
	* @private
	* @param {Object} source The object of property values to match.
	* @returns {Function} Returns the new spec function.
	*/
	function baseMatches(source) {
		var matchData = getMatchData(source);
		if (matchData.length == 1 && matchData[0][2]) return matchesStrictComparable(matchData[0][0], matchData[0][1]);
		return function(object) {
			return object === source || baseIsMatch(object, source, matchData);
		};
	}
	module.exports = baseMatches;
}));
// ../../node_modules/lodash/isSymbol.js
var require_isSymbol = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGetTag = require__baseGetTag(), isObjectLike = require_isObjectLike();
	/** `Object#toString` result references. */
	var symbolTag = "[object Symbol]";
	/**
	* Checks if `value` is classified as a `Symbol` primitive or object.
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a symbol, else `false`.
	* @example
	*
	* _.isSymbol(Symbol.iterator);
	* // => true
	*
	* _.isSymbol('abc');
	* // => false
	*/
	function isSymbol(value) {
		return typeof value == "symbol" || isObjectLike(value) && baseGetTag(value) == symbolTag;
	}
	module.exports = isSymbol;
}));
// ../../node_modules/lodash/_isKey.js
var require__isKey = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isArray = require_isArray(), isSymbol = require_isSymbol();
	/** Used to match property names within property paths. */
	var reIsDeepProp = /\.|\[(?:[^[\]]*|(["'])(?:(?!\1)[^\\]|\\.)*?\1)\]/, reIsPlainProp = /^\w*$/;
	/**
	* Checks if `value` is a property name and not a property path.
	*
	* @private
	* @param {*} value The value to check.
	* @param {Object} [object] The object to query keys on.
	* @returns {boolean} Returns `true` if `value` is a property name, else `false`.
	*/
	function isKey(value, object) {
		if (isArray(value)) return false;
		var type = typeof value;
		if (type == "number" || type == "symbol" || type == "boolean" || value == null || isSymbol(value)) return true;
		return reIsPlainProp.test(value) || !reIsDeepProp.test(value) || object != null && value in Object(object);
	}
	module.exports = isKey;
}));
// ../../node_modules/lodash/memoize.js
var require_memoize = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var MapCache = require__MapCache();
	/** Error message constants. */
	var FUNC_ERROR_TEXT = "Expected a function";
	/**
	* Creates a function that memoizes the result of `func`. If `resolver` is
	* provided, it determines the cache key for storing the result based on the
	* arguments provided to the memoized function. By default, the first argument
	* provided to the memoized function is used as the map cache key. The `func`
	* is invoked with the `this` binding of the memoized function.
	*
	* **Note:** The cache is exposed as the `cache` property on the memoized
	* function. Its creation may be customized by replacing the `_.memoize.Cache`
	* constructor with one whose instances implement the
	* [`Map`](http://ecma-international.org/ecma-262/7.0/#sec-properties-of-the-map-prototype-object)
	* method interface of `clear`, `delete`, `get`, `has`, and `set`.
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Function
	* @param {Function} func The function to have its output memoized.
	* @param {Function} [resolver] The function to resolve the cache key.
	* @returns {Function} Returns the new memoized function.
	* @example
	*
	* var object = { 'a': 1, 'b': 2 };
	* var other = { 'c': 3, 'd': 4 };
	*
	* var values = _.memoize(_.values);
	* values(object);
	* // => [1, 2]
	*
	* values(other);
	* // => [3, 4]
	*
	* object.a = 2;
	* values(object);
	* // => [1, 2]
	*
	* // Modify the result cache.
	* values.cache.set(object, ['a', 'b']);
	* values(object);
	* // => ['a', 'b']
	*
	* // Replace `_.memoize.Cache`.
	* _.memoize.Cache = WeakMap;
	*/
	function memoize(func, resolver) {
		if (typeof func != "function" || resolver != null && typeof resolver != "function") throw new TypeError(FUNC_ERROR_TEXT);
		var memoized = function() {
			var args = arguments, key = resolver ? resolver.apply(this, args) : args[0], cache = memoized.cache;
			if (cache.has(key)) return cache.get(key);
			var result = func.apply(this, args);
			memoized.cache = cache.set(key, result) || cache;
			return result;
		};
		memoized.cache = new (memoize.Cache || MapCache)();
		return memoized;
	}
	memoize.Cache = MapCache;
	module.exports = memoize;
}));
// ../../node_modules/lodash/_memoizeCapped.js
var require__memoizeCapped = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var memoize = require_memoize();
	/** Used as the maximum memoize cache size. */
	var MAX_MEMOIZE_SIZE = 500;
	/**
	* A specialized version of `_.memoize` which clears the memoized function's
	* cache when it exceeds `MAX_MEMOIZE_SIZE`.
	*
	* @private
	* @param {Function} func The function to have its output memoized.
	* @returns {Function} Returns the new memoized function.
	*/
	function memoizeCapped(func) {
		var result = memoize(func, function(key) {
			if (cache.size === MAX_MEMOIZE_SIZE) cache.clear();
			return key;
		});
		var cache = result.cache;
		return result;
	}
	module.exports = memoizeCapped;
}));
// ../../node_modules/lodash/_stringToPath.js
var require__stringToPath = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var memoizeCapped = require__memoizeCapped();
	/** Used to match property names within property paths. */
	var rePropName = /[^.[\]]+|\[(?:(-?\d+(?:\.\d+)?)|(["'])((?:(?!\2)[^\\]|\\.)*?)\2)\]|(?=(?:\.|\[\])(?:\.|\[\]|$))/g;
	/** Used to match backslashes in property paths. */
	var reEscapeChar = /\\(\\)?/g;
	module.exports = memoizeCapped(function(string) {
		var result = [];
		if (string.charCodeAt(0) === 46) result.push("");
		string.replace(rePropName, function(match, number, quote, subString) {
			result.push(quote ? subString.replace(reEscapeChar, "$1") : number || match);
		});
		return result;
	});
}));
// ../../node_modules/lodash/_arrayMap.js
var require__arrayMap = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* A specialized version of `_.map` for arrays without support for iteratee
	* shorthands.
	*
	* @private
	* @param {Array} [array] The array to iterate over.
	* @param {Function} iteratee The function invoked per iteration.
	* @returns {Array} Returns the new mapped array.
	*/
	function arrayMap(array, iteratee) {
		var index = -1, length = array == null ? 0 : array.length, result = Array(length);
		while (++index < length) result[index] = iteratee(array[index], index, array);
		return result;
	}
	module.exports = arrayMap;
}));
// ../../node_modules/lodash/_baseToString.js
var require__baseToString = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Symbol = require__Symbol(), arrayMap = require__arrayMap(), isArray = require_isArray(), isSymbol = require_isSymbol();
	/** Used to convert symbols to primitives and strings. */
	var symbolProto = Symbol ? Symbol.prototype : void 0, symbolToString = symbolProto ? symbolProto.toString : void 0;
	/**
	* The base implementation of `_.toString` which doesn't convert nullish
	* values to empty strings.
	*
	* @private
	* @param {*} value The value to process.
	* @returns {string} Returns the string.
	*/
	function baseToString(value) {
		if (typeof value == "string") return value;
		if (isArray(value)) return arrayMap(value, baseToString) + "";
		if (isSymbol(value)) return symbolToString ? symbolToString.call(value) : "";
		var result = value + "";
		return result == "0" && 1 / value == -1e400 ? "-0" : result;
	}
	module.exports = baseToString;
}));
// ../../node_modules/lodash/toString.js
var require_toString = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseToString = require__baseToString();
	/**
	* Converts `value` to a string. An empty string is returned for `null`
	* and `undefined` values. The sign of `-0` is preserved.
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Lang
	* @param {*} value The value to convert.
	* @returns {string} Returns the converted string.
	* @example
	*
	* _.toString(null);
	* // => ''
	*
	* _.toString(-0);
	* // => '-0'
	*
	* _.toString([1, 2, 3]);
	* // => '1,2,3'
	*/
	function toString(value) {
		return value == null ? "" : baseToString(value);
	}
	module.exports = toString;
}));
// ../../node_modules/lodash/_castPath.js
var require__castPath = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isArray = require_isArray(), isKey = require__isKey(), stringToPath = require__stringToPath(), toString = require_toString();
	/**
	* Casts `value` to a path array if it's not one.
	*
	* @private
	* @param {*} value The value to inspect.
	* @param {Object} [object] The object to query keys on.
	* @returns {Array} Returns the cast property path array.
	*/
	function castPath(value, object) {
		if (isArray(value)) return value;
		return isKey(value, object) ? [value] : stringToPath(toString(value));
	}
	module.exports = castPath;
}));
// ../../node_modules/lodash/_toKey.js
var require__toKey = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isSymbol = require_isSymbol();
	/**
	* Converts `value` to a string key if it's not a string or symbol.
	*
	* @private
	* @param {*} value The value to inspect.
	* @returns {string|symbol} Returns the key.
	*/
	function toKey(value) {
		if (typeof value == "string" || isSymbol(value)) return value;
		var result = value + "";
		return result == "0" && 1 / value == -1e400 ? "-0" : result;
	}
	module.exports = toKey;
}));
// ../../node_modules/lodash/_baseGet.js
var require__baseGet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var castPath = require__castPath(), toKey = require__toKey();
	/**
	* The base implementation of `_.get` without support for default values.
	*
	* @private
	* @param {Object} object The object to query.
	* @param {Array|string} path The path of the property to get.
	* @returns {*} Returns the resolved value.
	*/
	function baseGet(object, path) {
		path = castPath(path, object);
		var index = 0, length = path.length;
		while (object != null && index < length) object = object[toKey(path[index++])];
		return index && index == length ? object : void 0;
	}
	module.exports = baseGet;
}));
// ../../node_modules/lodash/get.js
var require_get = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGet = require__baseGet();
	/**
	* Gets the value at `path` of `object`. If the resolved value is
	* `undefined`, the `defaultValue` is returned in its place.
	*
	* @static
	* @memberOf _
	* @since 3.7.0
	* @category Object
	* @param {Object} object The object to query.
	* @param {Array|string} path The path of the property to get.
	* @param {*} [defaultValue] The value returned for `undefined` resolved values.
	* @returns {*} Returns the resolved value.
	* @example
	*
	* var object = { 'a': [{ 'b': { 'c': 3 } }] };
	*
	* _.get(object, 'a[0].b.c');
	* // => 3
	*
	* _.get(object, ['a', '0', 'b', 'c']);
	* // => 3
	*
	* _.get(object, 'a.b.c', 'default');
	* // => 'default'
	*/
	function get(object, path, defaultValue) {
		var result = object == null ? void 0 : baseGet(object, path);
		return result === void 0 ? defaultValue : result;
	}
	module.exports = get;
}));
// ../../node_modules/lodash/_baseHasIn.js
var require__baseHasIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.hasIn` without support for deep paths.
	*
	* @private
	* @param {Object} [object] The object to query.
	* @param {Array|string} key The key to check.
	* @returns {boolean} Returns `true` if `key` exists, else `false`.
	*/
	function baseHasIn(object, key) {
		return object != null && key in Object(object);
	}
	module.exports = baseHasIn;
}));
// ../../node_modules/lodash/_hasPath.js
var require__hasPath = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var castPath = require__castPath(), isArguments = require_isArguments(), isArray = require_isArray(), isIndex = require__isIndex(), isLength = require_isLength(), toKey = require__toKey();
	/**
	* Checks if `path` exists on `object`.
	*
	* @private
	* @param {Object} object The object to query.
	* @param {Array|string} path The path to check.
	* @param {Function} hasFunc The function to check properties.
	* @returns {boolean} Returns `true` if `path` exists, else `false`.
	*/
	function hasPath(object, path, hasFunc) {
		path = castPath(path, object);
		var index = -1, length = path.length, result = false;
		while (++index < length) {
			var key = toKey(path[index]);
			if (!(result = object != null && hasFunc(object, key))) break;
			object = object[key];
		}
		if (result || ++index != length) return result;
		length = object == null ? 0 : object.length;
		return !!length && isLength(length) && isIndex(key, length) && (isArray(object) || isArguments(object));
	}
	module.exports = hasPath;
}));
// ../../node_modules/lodash/hasIn.js
var require_hasIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseHasIn = require__baseHasIn(), hasPath = require__hasPath();
	/**
	* Checks if `path` is a direct or inherited property of `object`.
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Object
	* @param {Object} object The object to query.
	* @param {Array|string} path The path to check.
	* @returns {boolean} Returns `true` if `path` exists, else `false`.
	* @example
	*
	* var object = _.create({ 'a': _.create({ 'b': 2 }) });
	*
	* _.hasIn(object, 'a');
	* // => true
	*
	* _.hasIn(object, 'a.b');
	* // => true
	*
	* _.hasIn(object, ['a', 'b']);
	* // => true
	*
	* _.hasIn(object, 'b');
	* // => false
	*/
	function hasIn(object, path) {
		return object != null && hasPath(object, path, baseHasIn);
	}
	module.exports = hasIn;
}));
// ../../node_modules/lodash/_baseMatchesProperty.js
var require__baseMatchesProperty = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIsEqual = require__baseIsEqual(), get = require_get(), hasIn = require_hasIn(), isKey = require__isKey(), isStrictComparable = require__isStrictComparable(), matchesStrictComparable = require__matchesStrictComparable(), toKey = require__toKey();
	/**
	* The base implementation of `_.matchesProperty` which doesn't clone `srcValue`.
	*
	* @private
	* @param {string} path The path of the property to get.
	* @param {*} srcValue The value to match.
	* @returns {Function} Returns the new spec function.
	*/
	function baseMatchesProperty(path, srcValue) {
		if (isKey(path) && isStrictComparable(srcValue)) return matchesStrictComparable(toKey(path), srcValue);
		return function(object) {
			var objValue = get(object, path);
			return objValue === void 0 && objValue === srcValue ? hasIn(object, path) : baseIsEqual(srcValue, objValue, 3);
		};
	}
	module.exports = baseMatchesProperty;
}));
// ../../node_modules/lodash/_baseProperty.js
var require__baseProperty = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.property` without support for deep paths.
	*
	* @private
	* @param {string} key The key of the property to get.
	* @returns {Function} Returns the new accessor function.
	*/
	function baseProperty(key) {
		return function(object) {
			return object == null ? void 0 : object[key];
		};
	}
	module.exports = baseProperty;
}));
// ../../node_modules/lodash/_basePropertyDeep.js
var require__basePropertyDeep = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGet = require__baseGet();
	/**
	* A specialized version of `baseProperty` which supports deep paths.
	*
	* @private
	* @param {Array|string} path The path of the property to get.
	* @returns {Function} Returns the new accessor function.
	*/
	function basePropertyDeep(path) {
		return function(object) {
			return baseGet(object, path);
		};
	}
	module.exports = basePropertyDeep;
}));
// ../../node_modules/lodash/property.js
var require_property = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseProperty = require__baseProperty(), basePropertyDeep = require__basePropertyDeep(), isKey = require__isKey(), toKey = require__toKey();
	/**
	* Creates a function that returns the value at `path` of a given object.
	*
	* @static
	* @memberOf _
	* @since 2.4.0
	* @category Util
	* @param {Array|string} path The path of the property to get.
	* @returns {Function} Returns the new accessor function.
	* @example
	*
	* var objects = [
	*   { 'a': { 'b': 2 } },
	*   { 'a': { 'b': 1 } }
	* ];
	*
	* _.map(objects, _.property('a.b'));
	* // => [2, 1]
	*
	* _.map(_.sortBy(objects, _.property(['a', 'b'])), 'a.b');
	* // => [1, 2]
	*/
	function property(path) {
		return isKey(path) ? baseProperty(toKey(path)) : basePropertyDeep(path);
	}
	module.exports = property;
}));
// ../../node_modules/lodash/_baseIteratee.js
var require__baseIteratee = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseMatches = require__baseMatches(), baseMatchesProperty = require__baseMatchesProperty(), identity = require_identity(), isArray = require_isArray(), property = require_property();
	/**
	* The base implementation of `_.iteratee`.
	*
	* @private
	* @param {*} [value=_.identity] The value to convert to an iteratee.
	* @returns {Function} Returns the iteratee.
	*/
	function baseIteratee(value) {
		if (typeof value == "function") return value;
		if (value == null) return identity;
		if (typeof value == "object") return isArray(value) ? baseMatchesProperty(value[0], value[1]) : baseMatches(value);
		return property(value);
	}
	module.exports = baseIteratee;
}));
// ../../node_modules/lodash/filter.js
var require_filter = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayFilter = require__arrayFilter(), baseFilter = require__baseFilter(), baseIteratee = require__baseIteratee(), isArray = require_isArray();
	/**
	* Iterates over elements of `collection`, returning an array of all elements
	* `predicate` returns truthy for. The predicate is invoked with three
	* arguments: (value, index|key, collection).
	*
	* **Note:** Unlike `_.remove`, this method returns a new array.
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Collection
	* @param {Array|Object} collection The collection to iterate over.
	* @param {Function} [predicate=_.identity] The function invoked per iteration.
	* @returns {Array} Returns the new filtered array.
	* @see _.reject
	* @example
	*
	* var users = [
	*   { 'user': 'barney', 'age': 36, 'active': true },
	*   { 'user': 'fred',   'age': 40, 'active': false }
	* ];
	*
	* _.filter(users, function(o) { return !o.active; });
	* // => objects for ['fred']
	*
	* // The `_.matches` iteratee shorthand.
	* _.filter(users, { 'age': 36, 'active': true });
	* // => objects for ['barney']
	*
	* // The `_.matchesProperty` iteratee shorthand.
	* _.filter(users, ['active', false]);
	* // => objects for ['fred']
	*
	* // The `_.property` iteratee shorthand.
	* _.filter(users, 'active');
	* // => objects for ['barney']
	*
	* // Combining several predicates using `_.overEvery` or `_.overSome`.
	* _.filter(users, _.overSome([{ 'age': 36 }, ['age', 40]]));
	* // => objects for ['fred', 'barney']
	*/
	function filter(collection, predicate) {
		return (isArray(collection) ? arrayFilter : baseFilter)(collection, baseIteratee(predicate, 3));
	}
	module.exports = filter;
}));
// ../../node_modules/lodash/_baseHas.js
var require__baseHas = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* The base implementation of `_.has` without support for deep paths.
	*
	* @private
	* @param {Object} [object] The object to query.
	* @param {Array|string} key The key to check.
	* @returns {boolean} Returns `true` if `key` exists, else `false`.
	*/
	function baseHas(object, key) {
		return object != null && hasOwnProperty.call(object, key);
	}
	module.exports = baseHas;
}));
// ../../node_modules/lodash/has.js
var require_has = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseHas = require__baseHas(), hasPath = require__hasPath();
	/**
	* Checks if `path` is a direct property of `object`.
	*
	* @static
	* @since 0.1.0
	* @memberOf _
	* @category Object
	* @param {Object} object The object to query.
	* @param {Array|string} path The path to check.
	* @returns {boolean} Returns `true` if `path` exists, else `false`.
	* @example
	*
	* var object = { 'a': { 'b': 2 } };
	* var other = _.create({ 'a': _.create({ 'b': 2 }) });
	*
	* _.has(object, 'a');
	* // => true
	*
	* _.has(object, 'a.b');
	* // => true
	*
	* _.has(object, ['a', 'b']);
	* // => true
	*
	* _.has(other, 'a');
	* // => false
	*/
	function has(object, path) {
		return object != null && hasPath(object, path, baseHas);
	}
	module.exports = has;
}));
// ../../node_modules/lodash/isEmpty.js
var require_isEmpty = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseKeys = require__baseKeys(), getTag = require__getTag(), isArguments = require_isArguments(), isArray = require_isArray(), isArrayLike = require_isArrayLike(), isBuffer = require_isBuffer(), isPrototype = require__isPrototype(), isTypedArray = require_isTypedArray();
	/** `Object#toString` result references. */
	var mapTag = "[object Map]", setTag = "[object Set]";
	/** Used to check objects for own properties. */
	var hasOwnProperty = Object.prototype.hasOwnProperty;
	/**
	* Checks if `value` is an empty object, collection, map, or set.
	*
	* Objects are considered empty if they have no own enumerable string keyed
	* properties.
	*
	* Array-like values such as `arguments` objects, arrays, buffers, strings, or
	* jQuery-like collections are considered empty if they have a `length` of `0`.
	* Similarly, maps and sets are considered empty if they have a `size` of `0`.
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is empty, else `false`.
	* @example
	*
	* _.isEmpty(null);
	* // => true
	*
	* _.isEmpty(true);
	* // => true
	*
	* _.isEmpty(1);
	* // => true
	*
	* _.isEmpty([1, 2, 3]);
	* // => false
	*
	* _.isEmpty({ 'a': 1 });
	* // => false
	*/
	function isEmpty(value) {
		if (value == null) return true;
		if (isArrayLike(value) && (isArray(value) || typeof value == "string" || typeof value.splice == "function" || isBuffer(value) || isTypedArray(value) || isArguments(value))) return !value.length;
		var tag = getTag(value);
		if (tag == mapTag || tag == setTag) return !value.size;
		if (isPrototype(value)) return !baseKeys(value).length;
		for (var key in value) if (hasOwnProperty.call(value, key)) return false;
		return true;
	}
	module.exports = isEmpty;
}));
// ../../node_modules/lodash/isUndefined.js
var require_isUndefined = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Checks if `value` is `undefined`.
	*
	* @static
	* @since 0.1.0
	* @memberOf _
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is `undefined`, else `false`.
	* @example
	*
	* _.isUndefined(void 0);
	* // => true
	*
	* _.isUndefined(null);
	* // => false
	*/
	function isUndefined(value) {
		return value === void 0;
	}
	module.exports = isUndefined;
}));
// ../../node_modules/lodash/_baseMap.js
var require__baseMap = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseEach = require__baseEach(), isArrayLike = require_isArrayLike();
	/**
	* The base implementation of `_.map` without support for iteratee shorthands.
	*
	* @private
	* @param {Array|Object} collection The collection to iterate over.
	* @param {Function} iteratee The function invoked per iteration.
	* @returns {Array} Returns the new mapped array.
	*/
	function baseMap(collection, iteratee) {
		var index = -1, result = isArrayLike(collection) ? Array(collection.length) : [];
		baseEach(collection, function(value, key, collection) {
			result[++index] = iteratee(value, key, collection);
		});
		return result;
	}
	module.exports = baseMap;
}));
// ../../node_modules/lodash/map.js
var require_map = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayMap = require__arrayMap(), baseIteratee = require__baseIteratee(), baseMap = require__baseMap(), isArray = require_isArray();
	/**
	* Creates an array of values by running each element in `collection` thru
	* `iteratee`. The iteratee is invoked with three arguments:
	* (value, index|key, collection).
	*
	* Many lodash methods are guarded to work as iteratees for methods like
	* `_.every`, `_.filter`, `_.map`, `_.mapValues`, `_.reject`, and `_.some`.
	*
	* The guarded methods are:
	* `ary`, `chunk`, `curry`, `curryRight`, `drop`, `dropRight`, `every`,
	* `fill`, `invert`, `parseInt`, `random`, `range`, `rangeRight`, `repeat`,
	* `sampleSize`, `slice`, `some`, `sortBy`, `split`, `take`, `takeRight`,
	* `template`, `trim`, `trimEnd`, `trimStart`, and `words`
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Collection
	* @param {Array|Object} collection The collection to iterate over.
	* @param {Function} [iteratee=_.identity] The function invoked per iteration.
	* @returns {Array} Returns the new mapped array.
	* @example
	*
	* function square(n) {
	*   return n * n;
	* }
	*
	* _.map([4, 8], square);
	* // => [16, 64]
	*
	* _.map({ 'a': 4, 'b': 8 }, square);
	* // => [16, 64] (iteration order is not guaranteed)
	*
	* var users = [
	*   { 'user': 'barney' },
	*   { 'user': 'fred' }
	* ];
	*
	* // The `_.property` iteratee shorthand.
	* _.map(users, 'user');
	* // => ['barney', 'fred']
	*/
	function map(collection, iteratee) {
		return (isArray(collection) ? arrayMap : baseMap)(collection, baseIteratee(iteratee, 3));
	}
	module.exports = map;
}));
// ../../node_modules/lodash/_arrayReduce.js
var require__arrayReduce = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* A specialized version of `_.reduce` for arrays without support for
	* iteratee shorthands.
	*
	* @private
	* @param {Array} [array] The array to iterate over.
	* @param {Function} iteratee The function invoked per iteration.
	* @param {*} [accumulator] The initial value.
	* @param {boolean} [initAccum] Specify using the first element of `array` as
	*  the initial value.
	* @returns {*} Returns the accumulated value.
	*/
	function arrayReduce(array, iteratee, accumulator, initAccum) {
		var index = -1, length = array == null ? 0 : array.length;
		if (initAccum && length) accumulator = array[++index];
		while (++index < length) accumulator = iteratee(accumulator, array[index], index, array);
		return accumulator;
	}
	module.exports = arrayReduce;
}));
// ../../node_modules/lodash/_baseReduce.js
var require__baseReduce = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.reduce` and `_.reduceRight`, without support
	* for iteratee shorthands, which iterates over `collection` using `eachFunc`.
	*
	* @private
	* @param {Array|Object} collection The collection to iterate over.
	* @param {Function} iteratee The function invoked per iteration.
	* @param {*} accumulator The initial value.
	* @param {boolean} initAccum Specify using the first or last element of
	*  `collection` as the initial value.
	* @param {Function} eachFunc The function to iterate over `collection`.
	* @returns {*} Returns the accumulated value.
	*/
	function baseReduce(collection, iteratee, accumulator, initAccum, eachFunc) {
		eachFunc(collection, function(value, index, collection) {
			accumulator = initAccum ? (initAccum = false, value) : iteratee(accumulator, value, index, collection);
		});
		return accumulator;
	}
	module.exports = baseReduce;
}));
// ../../node_modules/lodash/reduce.js
var require_reduce = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayReduce = require__arrayReduce(), baseEach = require__baseEach(), baseIteratee = require__baseIteratee(), baseReduce = require__baseReduce(), isArray = require_isArray();
	/**
	* Reduces `collection` to a value which is the accumulated result of running
	* each element in `collection` thru `iteratee`, where each successive
	* invocation is supplied the return value of the previous. If `accumulator`
	* is not given, the first element of `collection` is used as the initial
	* value. The iteratee is invoked with four arguments:
	* (accumulator, value, index|key, collection).
	*
	* Many lodash methods are guarded to work as iteratees for methods like
	* `_.reduce`, `_.reduceRight`, and `_.transform`.
	*
	* The guarded methods are:
	* `assign`, `defaults`, `defaultsDeep`, `includes`, `merge`, `orderBy`,
	* and `sortBy`
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Collection
	* @param {Array|Object} collection The collection to iterate over.
	* @param {Function} [iteratee=_.identity] The function invoked per iteration.
	* @param {*} [accumulator] The initial value.
	* @returns {*} Returns the accumulated value.
	* @see _.reduceRight
	* @example
	*
	* _.reduce([1, 2], function(sum, n) {
	*   return sum + n;
	* }, 0);
	* // => 3
	*
	* _.reduce({ 'a': 1, 'b': 2, 'c': 1 }, function(result, value, key) {
	*   (result[value] || (result[value] = [])).push(key);
	*   return result;
	* }, {});
	* // => { '1': ['a', 'c'], '2': ['b'] } (iteration order is not guaranteed)
	*/
	function reduce(collection, iteratee, accumulator) {
		var func = isArray(collection) ? arrayReduce : baseReduce, initAccum = arguments.length < 3;
		return func(collection, baseIteratee(iteratee, 4), accumulator, initAccum, baseEach);
	}
	module.exports = reduce;
}));
// ../../node_modules/lodash/isString.js
var require_isString = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGetTag = require__baseGetTag(), isArray = require_isArray(), isObjectLike = require_isObjectLike();
	/** `Object#toString` result references. */
	var stringTag = "[object String]";
	/**
	* Checks if `value` is classified as a `String` primitive or object.
	*
	* @static
	* @since 0.1.0
	* @memberOf _
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a string, else `false`.
	* @example
	*
	* _.isString('abc');
	* // => true
	*
	* _.isString(1);
	* // => false
	*/
	function isString(value) {
		return typeof value == "string" || !isArray(value) && isObjectLike(value) && baseGetTag(value) == stringTag;
	}
	module.exports = isString;
}));
// ../../node_modules/lodash/_asciiSize.js
var require__asciiSize = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__baseProperty()("length");
}));
// ../../node_modules/lodash/_hasUnicode.js
var require__hasUnicode = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used to detect strings with [zero-width joiners or code points from the astral planes](http://eev.ee/blog/2015/09/12/dark-corners-of-unicode/). */
	var reHasUnicode = RegExp("[\\u200d\\ud800-\\udfff\\u0300-\\u036f\\ufe20-\\ufe2f\\u20d0-\\u20ff\\ufe0e\\ufe0f]");
	/**
	* Checks if `string` contains Unicode symbols.
	*
	* @private
	* @param {string} string The string to inspect.
	* @returns {boolean} Returns `true` if a symbol is found, else `false`.
	*/
	function hasUnicode(string) {
		return reHasUnicode.test(string);
	}
	module.exports = hasUnicode;
}));
// ../../node_modules/lodash/_unicodeSize.js
var require__unicodeSize = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used to compose unicode character classes. */
	var rsAstralRange = "\\ud800-\\udfff", 
	/** Used to compose unicode capture groups. */
	rsAstral = "[" + rsAstralRange + "]", rsCombo = "[\\u0300-\\u036f\\ufe20-\\ufe2f\\u20d0-\\u20ff]", rsFitz = "\\ud83c[\\udffb-\\udfff]", rsModifier = "(?:" + rsCombo + "|" + rsFitz + ")", rsNonAstral = "[^" + rsAstralRange + "]", rsRegional = "(?:\\ud83c[\\udde6-\\uddff]){2}", rsSurrPair = "[\\ud800-\\udbff][\\udc00-\\udfff]";
	/** Used to compose unicode regexes. */
	var reOptMod = rsModifier + "?", rsOptVar = "[\\ufe0e\\ufe0f]?", rsOptJoin = "(?:\\u200d(?:" + [
		rsNonAstral,
		rsRegional,
		rsSurrPair
	].join("|") + ")" + rsOptVar + reOptMod + ")*", rsSeq = rsOptVar + reOptMod + rsOptJoin, rsSymbol = "(?:" + [
		rsNonAstral + rsCombo + "?",
		rsCombo,
		rsRegional,
		rsSurrPair,
		rsAstral
	].join("|") + ")";
	/** Used to match [string symbols](https://mathiasbynens.be/notes/javascript-unicode). */
	var reUnicode = RegExp(rsFitz + "(?=" + rsFitz + ")|" + rsSymbol + rsSeq, "g");
	/**
	* Gets the size of a Unicode `string`.
	*
	* @private
	* @param {string} string The string inspect.
	* @returns {number} Returns the string size.
	*/
	function unicodeSize(string) {
		var result = reUnicode.lastIndex = 0;
		while (reUnicode.test(string)) ++result;
		return result;
	}
	module.exports = unicodeSize;
}));
// ../../node_modules/lodash/_stringSize.js
var require__stringSize = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var asciiSize = require__asciiSize(), hasUnicode = require__hasUnicode(), unicodeSize = require__unicodeSize();
	/**
	* Gets the number of symbols in `string`.
	*
	* @private
	* @param {string} string The string to inspect.
	* @returns {number} Returns the string size.
	*/
	function stringSize(string) {
		return hasUnicode(string) ? unicodeSize(string) : asciiSize(string);
	}
	module.exports = stringSize;
}));
// ../../node_modules/lodash/size.js
var require_size = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseKeys = require__baseKeys(), getTag = require__getTag(), isArrayLike = require_isArrayLike(), isString = require_isString(), stringSize = require__stringSize();
	/** `Object#toString` result references. */
	var mapTag = "[object Map]", setTag = "[object Set]";
	/**
	* Gets the size of `collection` by returning its length for array-like
	* values or the number of own enumerable string keyed properties for objects.
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Collection
	* @param {Array|Object|string} collection The collection to inspect.
	* @returns {number} Returns the collection size.
	* @example
	*
	* _.size([1, 2, 3]);
	* // => 3
	*
	* _.size({ 'a': 1, 'b': 2 });
	* // => 2
	*
	* _.size('pebbles');
	* // => 7
	*/
	function size(collection) {
		if (collection == null) return 0;
		if (isArrayLike(collection)) return isString(collection) ? stringSize(collection) : collection.length;
		var tag = getTag(collection);
		if (tag == mapTag || tag == setTag) return collection.size;
		return baseKeys(collection).length;
	}
	module.exports = size;
}));
// ../../node_modules/lodash/transform.js
var require_transform = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayEach = require__arrayEach(), baseCreate = require__baseCreate(), baseForOwn = require__baseForOwn(), baseIteratee = require__baseIteratee(), getPrototype = require__getPrototype(), isArray = require_isArray(), isBuffer = require_isBuffer(), isFunction = require_isFunction(), isObject = require_isObject(), isTypedArray = require_isTypedArray();
	/**
	* An alternative to `_.reduce`; this method transforms `object` to a new
	* `accumulator` object which is the result of running each of its own
	* enumerable string keyed properties thru `iteratee`, with each invocation
	* potentially mutating the `accumulator` object. If `accumulator` is not
	* provided, a new object with the same `[[Prototype]]` will be used. The
	* iteratee is invoked with four arguments: (accumulator, value, key, object).
	* Iteratee functions may exit iteration early by explicitly returning `false`.
	*
	* @static
	* @memberOf _
	* @since 1.3.0
	* @category Object
	* @param {Object} object The object to iterate over.
	* @param {Function} [iteratee=_.identity] The function invoked per iteration.
	* @param {*} [accumulator] The custom accumulator value.
	* @returns {*} Returns the accumulated value.
	* @example
	*
	* _.transform([2, 3, 4], function(result, n) {
	*   result.push(n *= n);
	*   return n % 2 == 0;
	* }, []);
	* // => [4, 9]
	*
	* _.transform({ 'a': 1, 'b': 2, 'c': 1 }, function(result, value, key) {
	*   (result[value] || (result[value] = [])).push(key);
	* }, {});
	* // => { '1': ['a', 'c'], '2': ['b'] }
	*/
	function transform(object, iteratee, accumulator) {
		var isArr = isArray(object), isArrLike = isArr || isBuffer(object) || isTypedArray(object);
		iteratee = baseIteratee(iteratee, 4);
		if (accumulator == null) {
			var Ctor = object && object.constructor;
			if (isArrLike) accumulator = isArr ? new Ctor() : [];
			else if (isObject(object)) accumulator = isFunction(Ctor) ? baseCreate(getPrototype(object)) : {};
			else accumulator = {};
		}
		(isArrLike ? arrayEach : baseForOwn)(object, function(value, index, object) {
			return iteratee(accumulator, value, index, object);
		});
		return accumulator;
	}
	module.exports = transform;
}));
// ../../node_modules/lodash/_isFlattenable.js
var require__isFlattenable = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Symbol = require__Symbol(), isArguments = require_isArguments(), isArray = require_isArray();
	/** Built-in value references. */
	var spreadableSymbol = Symbol ? Symbol.isConcatSpreadable : void 0;
	/**
	* Checks if `value` is a flattenable `arguments` object or array.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is flattenable, else `false`.
	*/
	function isFlattenable(value) {
		return isArray(value) || isArguments(value) || !!(spreadableSymbol && value && value[spreadableSymbol]);
	}
	module.exports = isFlattenable;
}));
// ../../node_modules/lodash/_baseFlatten.js
var require__baseFlatten = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayPush = require__arrayPush(), isFlattenable = require__isFlattenable();
	/**
	* The base implementation of `_.flatten` with support for restricting flattening.
	*
	* @private
	* @param {Array} array The array to flatten.
	* @param {number} depth The maximum recursion depth.
	* @param {boolean} [predicate=isFlattenable] The function invoked per iteration.
	* @param {boolean} [isStrict] Restrict to values that pass `predicate` checks.
	* @param {Array} [result=[]] The initial result value.
	* @returns {Array} Returns the new flattened array.
	*/
	function baseFlatten(array, depth, predicate, isStrict, result) {
		var index = -1, length = array.length;
		predicate || (predicate = isFlattenable);
		result || (result = []);
		while (++index < length) {
			var value = array[index];
			if (depth > 0 && predicate(value)) {
				if (depth > 1) baseFlatten(value, depth - 1, predicate, isStrict, result);
				else arrayPush(result, value);
			} else if (!isStrict) result[result.length] = value;
		}
		return result;
	}
	module.exports = baseFlatten;
}));
// ../../node_modules/lodash/_apply.js
var require__apply = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* A faster alternative to `Function#apply`, this function invokes `func`
	* with the `this` binding of `thisArg` and the arguments of `args`.
	*
	* @private
	* @param {Function} func The function to invoke.
	* @param {*} thisArg The `this` binding of `func`.
	* @param {Array} args The arguments to invoke `func` with.
	* @returns {*} Returns the result of `func`.
	*/
	function apply(func, thisArg, args) {
		switch (args.length) {
			case 0: return func.call(thisArg);
			case 1: return func.call(thisArg, args[0]);
			case 2: return func.call(thisArg, args[0], args[1]);
			case 3: return func.call(thisArg, args[0], args[1], args[2]);
		}
		return func.apply(thisArg, args);
	}
	module.exports = apply;
}));
// ../../node_modules/lodash/_overRest.js
var require__overRest = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var apply = require__apply();
	var nativeMax = Math.max;
	/**
	* A specialized version of `baseRest` which transforms the rest array.
	*
	* @private
	* @param {Function} func The function to apply a rest parameter to.
	* @param {number} [start=func.length-1] The start position of the rest parameter.
	* @param {Function} transform The rest array transform.
	* @returns {Function} Returns the new function.
	*/
	function overRest(func, start, transform) {
		start = nativeMax(start === void 0 ? func.length - 1 : start, 0);
		return function() {
			var args = arguments, index = -1, length = nativeMax(args.length - start, 0), array = Array(length);
			while (++index < length) array[index] = args[start + index];
			index = -1;
			var otherArgs = Array(start + 1);
			while (++index < start) otherArgs[index] = args[index];
			otherArgs[start] = transform(array);
			return apply(func, this, otherArgs);
		};
	}
	module.exports = overRest;
}));
// ../../node_modules/lodash/_baseSetToString.js
var require__baseSetToString = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var constant = require_constant(), defineProperty = require__defineProperty(), identity = require_identity();
	module.exports = !defineProperty ? identity : function(func, string) {
		return defineProperty(func, "toString", {
			"configurable": true,
			"enumerable": false,
			"value": constant(string),
			"writable": true
		});
	};
}));
// ../../node_modules/lodash/_shortOut.js
var require__shortOut = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used to detect hot functions by number of calls within a span of milliseconds. */
	var HOT_COUNT = 800, HOT_SPAN = 16;
	var nativeNow = Date.now;
	/**
	* Creates a function that'll short out and invoke `identity` instead
	* of `func` when it's called `HOT_COUNT` or more times in `HOT_SPAN`
	* milliseconds.
	*
	* @private
	* @param {Function} func The function to restrict.
	* @returns {Function} Returns the new shortable function.
	*/
	function shortOut(func) {
		var count = 0, lastCalled = 0;
		return function() {
			var stamp = nativeNow(), remaining = HOT_SPAN - (stamp - lastCalled);
			lastCalled = stamp;
			if (remaining > 0) {
				if (++count >= HOT_COUNT) return arguments[0];
			} else count = 0;
			return func.apply(void 0, arguments);
		};
	}
	module.exports = shortOut;
}));
// ../../node_modules/lodash/_setToString.js
var require__setToString = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseSetToString = require__baseSetToString();
	module.exports = require__shortOut()(baseSetToString);
}));
// ../../node_modules/lodash/_baseRest.js
var require__baseRest = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var identity = require_identity(), overRest = require__overRest(), setToString = require__setToString();
	/**
	* The base implementation of `_.rest` which doesn't validate or coerce arguments.
	*
	* @private
	* @param {Function} func The function to apply a rest parameter to.
	* @param {number} [start=func.length-1] The start position of the rest parameter.
	* @returns {Function} Returns the new function.
	*/
	function baseRest(func, start) {
		return setToString(overRest(func, start, identity), func + "");
	}
	module.exports = baseRest;
}));
// ../../node_modules/lodash/_baseFindIndex.js
var require__baseFindIndex = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.findIndex` and `_.findLastIndex` without
	* support for iteratee shorthands.
	*
	* @private
	* @param {Array} array The array to inspect.
	* @param {Function} predicate The function invoked per iteration.
	* @param {number} fromIndex The index to search from.
	* @param {boolean} [fromRight] Specify iterating from right to left.
	* @returns {number} Returns the index of the matched value, else `-1`.
	*/
	function baseFindIndex(array, predicate, fromIndex, fromRight) {
		var length = array.length, index = fromIndex + (fromRight ? 1 : -1);
		while (fromRight ? index-- : ++index < length) if (predicate(array[index], index, array)) return index;
		return -1;
	}
	module.exports = baseFindIndex;
}));
// ../../node_modules/lodash/_baseIsNaN.js
var require__baseIsNaN = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.isNaN` without support for number objects.
	*
	* @private
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is `NaN`, else `false`.
	*/
	function baseIsNaN(value) {
		return value !== value;
	}
	module.exports = baseIsNaN;
}));
// ../../node_modules/lodash/_strictIndexOf.js
var require__strictIndexOf = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* A specialized version of `_.indexOf` which performs strict equality
	* comparisons of values, i.e. `===`.
	*
	* @private
	* @param {Array} array The array to inspect.
	* @param {*} value The value to search for.
	* @param {number} fromIndex The index to search from.
	* @returns {number} Returns the index of the matched value, else `-1`.
	*/
	function strictIndexOf(array, value, fromIndex) {
		var index = fromIndex - 1, length = array.length;
		while (++index < length) if (array[index] === value) return index;
		return -1;
	}
	module.exports = strictIndexOf;
}));
// ../../node_modules/lodash/_baseIndexOf.js
var require__baseIndexOf = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseFindIndex = require__baseFindIndex(), baseIsNaN = require__baseIsNaN(), strictIndexOf = require__strictIndexOf();
	/**
	* The base implementation of `_.indexOf` without `fromIndex` bounds checks.
	*
	* @private
	* @param {Array} array The array to inspect.
	* @param {*} value The value to search for.
	* @param {number} fromIndex The index to search from.
	* @returns {number} Returns the index of the matched value, else `-1`.
	*/
	function baseIndexOf(array, value, fromIndex) {
		return value === value ? strictIndexOf(array, value, fromIndex) : baseFindIndex(array, baseIsNaN, fromIndex);
	}
	module.exports = baseIndexOf;
}));
// ../../node_modules/lodash/_arrayIncludes.js
var require__arrayIncludes = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIndexOf = require__baseIndexOf();
	/**
	* A specialized version of `_.includes` for arrays without support for
	* specifying an index to search from.
	*
	* @private
	* @param {Array} [array] The array to inspect.
	* @param {*} target The value to search for.
	* @returns {boolean} Returns `true` if `target` is found, else `false`.
	*/
	function arrayIncludes(array, value) {
		return !!(array == null ? 0 : array.length) && baseIndexOf(array, value, 0) > -1;
	}
	module.exports = arrayIncludes;
}));
// ../../node_modules/lodash/_arrayIncludesWith.js
var require__arrayIncludesWith = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* This function is like `arrayIncludes` except that it accepts a comparator.
	*
	* @private
	* @param {Array} [array] The array to inspect.
	* @param {*} target The value to search for.
	* @param {Function} comparator The comparator invoked per element.
	* @returns {boolean} Returns `true` if `target` is found, else `false`.
	*/
	function arrayIncludesWith(array, value, comparator) {
		var index = -1, length = array == null ? 0 : array.length;
		while (++index < length) if (comparator(value, array[index])) return true;
		return false;
	}
	module.exports = arrayIncludesWith;
}));
// ../../node_modules/lodash/noop.js
var require_noop = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* This method returns `undefined`.
	*
	* @static
	* @memberOf _
	* @since 2.3.0
	* @category Util
	* @example
	*
	* _.times(2, _.noop);
	* // => [undefined, undefined]
	*/
	function noop() {}
	module.exports = noop;
}));
// ../../node_modules/lodash/_createSet.js
var require__createSet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Set = require__Set(), noop = require_noop(), setToArray = require__setToArray();
	module.exports = !(Set && 1 / setToArray(new Set([, -0]))[1] == 1 / 0) ? noop : function(values) {
		return new Set(values);
	};
}));
// ../../node_modules/lodash/_baseUniq.js
var require__baseUniq = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var SetCache = require__SetCache(), arrayIncludes = require__arrayIncludes(), arrayIncludesWith = require__arrayIncludesWith(), cacheHas = require__cacheHas(), createSet = require__createSet(), setToArray = require__setToArray();
	/** Used as the size to enable large array optimizations. */
	var LARGE_ARRAY_SIZE = 200;
	/**
	* The base implementation of `_.uniqBy` without support for iteratee shorthands.
	*
	* @private
	* @param {Array} array The array to inspect.
	* @param {Function} [iteratee] The iteratee invoked per element.
	* @param {Function} [comparator] The comparator invoked per element.
	* @returns {Array} Returns the new duplicate free array.
	*/
	function baseUniq(array, iteratee, comparator) {
		var index = -1, includes = arrayIncludes, length = array.length, isCommon = true, result = [], seen = result;
		if (comparator) {
			isCommon = false;
			includes = arrayIncludesWith;
		} else if (length >= LARGE_ARRAY_SIZE) {
			var set = iteratee ? null : createSet(array);
			if (set) return setToArray(set);
			isCommon = false;
			includes = cacheHas;
			seen = new SetCache();
		} else seen = iteratee ? [] : result;
		outer: while (++index < length) {
			var value = array[index], computed = iteratee ? iteratee(value) : value;
			value = comparator || value !== 0 ? value : 0;
			if (isCommon && computed === computed) {
				var seenIndex = seen.length;
				while (seenIndex--) if (seen[seenIndex] === computed) continue outer;
				if (iteratee) seen.push(computed);
				result.push(value);
			} else if (!includes(seen, computed, comparator)) {
				if (seen !== result) seen.push(computed);
				result.push(value);
			}
		}
		return result;
	}
	module.exports = baseUniq;
}));
// ../../node_modules/lodash/isArrayLikeObject.js
var require_isArrayLikeObject = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isArrayLike = require_isArrayLike(), isObjectLike = require_isObjectLike();
	/**
	* This method is like `_.isArrayLike` except that it also checks if `value`
	* is an object.
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is an array-like object,
	*  else `false`.
	* @example
	*
	* _.isArrayLikeObject([1, 2, 3]);
	* // => true
	*
	* _.isArrayLikeObject(document.body.children);
	* // => true
	*
	* _.isArrayLikeObject('abc');
	* // => false
	*
	* _.isArrayLikeObject(_.noop);
	* // => false
	*/
	function isArrayLikeObject(value) {
		return isObjectLike(value) && isArrayLike(value);
	}
	module.exports = isArrayLikeObject;
}));
// ../../node_modules/lodash/union.js
var require_union = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseFlatten = require__baseFlatten(), baseRest = require__baseRest(), baseUniq = require__baseUniq(), isArrayLikeObject = require_isArrayLikeObject();
	module.exports = baseRest(function(arrays) {
		return baseUniq(baseFlatten(arrays, 1, isArrayLikeObject, true));
	});
}));
// ../../node_modules/lodash/_baseValues.js
var require__baseValues = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayMap = require__arrayMap();
	/**
	* The base implementation of `_.values` and `_.valuesIn` which creates an
	* array of `object` property values corresponding to the property names
	* of `props`.
	*
	* @private
	* @param {Object} object The object to query.
	* @param {Array} props The property names to get values for.
	* @returns {Object} Returns the array of property values.
	*/
	function baseValues(object, props) {
		return arrayMap(props, function(key) {
			return object[key];
		});
	}
	module.exports = baseValues;
}));
// ../../node_modules/lodash/values.js
var require_values = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseValues = require__baseValues(), keys = require_keys();
	/**
	* Creates an array of the own enumerable string keyed property values of `object`.
	*
	* **Note:** Non-object values are coerced to objects.
	*
	* @static
	* @since 0.1.0
	* @memberOf _
	* @category Object
	* @param {Object} object The object to query.
	* @returns {Array} Returns the array of property values.
	* @example
	*
	* function Foo() {
	*   this.a = 1;
	*   this.b = 2;
	* }
	*
	* Foo.prototype.c = 3;
	*
	* _.values(new Foo);
	* // => [1, 2] (iteration order is not guaranteed)
	*
	* _.values('hi');
	* // => ['h', 'i']
	*/
	function values(object) {
		return object == null ? [] : baseValues(object, keys(object));
	}
	module.exports = values;
}));
// ../../node_modules/graphlib/lib/lodash.js
var require_lodash$1 = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var lodash;
	if (typeof __require === "function") try {
		lodash = {
			clone: require_clone(),
			constant: require_constant(),
			each: require_each(),
			filter: require_filter(),
			has: require_has(),
			isArray: require_isArray(),
			isEmpty: require_isEmpty(),
			isFunction: require_isFunction(),
			isUndefined: require_isUndefined(),
			keys: require_keys(),
			map: require_map(),
			reduce: require_reduce(),
			size: require_size(),
			transform: require_transform(),
			union: require_union(),
			values: require_values()
		};
	} catch (e) {}
	if (!lodash) lodash = window._;
	module.exports = lodash;
}));
// ../../node_modules/graphlib/lib/graph.js
var require_graph = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	module.exports = Graph;
	var DEFAULT_EDGE_NAME = "\0";
	var GRAPH_NODE = "\0";
	var EDGE_KEY_DELIM = "";
	function Graph(opts) {
		this._isDirected = _.has(opts, "directed") ? opts.directed : true;
		this._isMultigraph = _.has(opts, "multigraph") ? opts.multigraph : false;
		this._isCompound = _.has(opts, "compound") ? opts.compound : false;
		this._label = void 0;
		this._defaultNodeLabelFn = _.constant(void 0);
		this._defaultEdgeLabelFn = _.constant(void 0);
		this._nodes = {};
		if (this._isCompound) {
			this._parent = {};
			this._children = {};
			this._children[GRAPH_NODE] = {};
		}
		this._in = {};
		this._preds = {};
		this._out = {};
		this._sucs = {};
		this._edgeObjs = {};
		this._edgeLabels = {};
	}
	Graph.prototype._nodeCount = 0;
	Graph.prototype._edgeCount = 0;
	Graph.prototype.isDirected = function() {
		return this._isDirected;
	};
	Graph.prototype.isMultigraph = function() {
		return this._isMultigraph;
	};
	Graph.prototype.isCompound = function() {
		return this._isCompound;
	};
	Graph.prototype.setGraph = function(label) {
		this._label = label;
		return this;
	};
	Graph.prototype.graph = function() {
		return this._label;
	};
	Graph.prototype.setDefaultNodeLabel = function(newDefault) {
		if (!_.isFunction(newDefault)) newDefault = _.constant(newDefault);
		this._defaultNodeLabelFn = newDefault;
		return this;
	};
	Graph.prototype.nodeCount = function() {
		return this._nodeCount;
	};
	Graph.prototype.nodes = function() {
		return _.keys(this._nodes);
	};
	Graph.prototype.sources = function() {
		var self = this;
		return _.filter(this.nodes(), function(v) {
			return _.isEmpty(self._in[v]);
		});
	};
	Graph.prototype.sinks = function() {
		var self = this;
		return _.filter(this.nodes(), function(v) {
			return _.isEmpty(self._out[v]);
		});
	};
	Graph.prototype.setNodes = function(vs, value) {
		var args = arguments;
		var self = this;
		_.each(vs, function(v) {
			if (args.length > 1) self.setNode(v, value);
			else self.setNode(v);
		});
		return this;
	};
	Graph.prototype.setNode = function(v, value) {
		if (_.has(this._nodes, v)) {
			if (arguments.length > 1) this._nodes[v] = value;
			return this;
		}
		this._nodes[v] = arguments.length > 1 ? value : this._defaultNodeLabelFn(v);
		if (this._isCompound) {
			this._parent[v] = GRAPH_NODE;
			this._children[v] = {};
			this._children[GRAPH_NODE][v] = true;
		}
		this._in[v] = {};
		this._preds[v] = {};
		this._out[v] = {};
		this._sucs[v] = {};
		++this._nodeCount;
		return this;
	};
	Graph.prototype.node = function(v) {
		return this._nodes[v];
	};
	Graph.prototype.hasNode = function(v) {
		return _.has(this._nodes, v);
	};
	Graph.prototype.removeNode = function(v) {
		var self = this;
		if (_.has(this._nodes, v)) {
			var removeEdge = function(e) {
				self.removeEdge(self._edgeObjs[e]);
			};
			delete this._nodes[v];
			if (this._isCompound) {
				this._removeFromParentsChildList(v);
				delete this._parent[v];
				_.each(this.children(v), function(child) {
					self.setParent(child);
				});
				delete this._children[v];
			}
			_.each(_.keys(this._in[v]), removeEdge);
			delete this._in[v];
			delete this._preds[v];
			_.each(_.keys(this._out[v]), removeEdge);
			delete this._out[v];
			delete this._sucs[v];
			--this._nodeCount;
		}
		return this;
	};
	Graph.prototype.setParent = function(v, parent) {
		if (!this._isCompound) throw new Error("Cannot set parent in a non-compound graph");
		if (_.isUndefined(parent)) parent = GRAPH_NODE;
		else {
			parent += "";
			for (var ancestor = parent; !_.isUndefined(ancestor); ancestor = this.parent(ancestor)) if (ancestor === v) throw new Error("Setting " + parent + " as parent of " + v + " would create a cycle");
			this.setNode(parent);
		}
		this.setNode(v);
		this._removeFromParentsChildList(v);
		this._parent[v] = parent;
		this._children[parent][v] = true;
		return this;
	};
	Graph.prototype._removeFromParentsChildList = function(v) {
		delete this._children[this._parent[v]][v];
	};
	Graph.prototype.parent = function(v) {
		if (this._isCompound) {
			var parent = this._parent[v];
			if (parent !== GRAPH_NODE) return parent;
		}
	};
	Graph.prototype.children = function(v) {
		if (_.isUndefined(v)) v = GRAPH_NODE;
		if (this._isCompound) {
			var children = this._children[v];
			if (children) return _.keys(children);
		} else if (v === GRAPH_NODE) return this.nodes();
		else if (this.hasNode(v)) return [];
	};
	Graph.prototype.predecessors = function(v) {
		var predsV = this._preds[v];
		if (predsV) return _.keys(predsV);
	};
	Graph.prototype.successors = function(v) {
		var sucsV = this._sucs[v];
		if (sucsV) return _.keys(sucsV);
	};
	Graph.prototype.neighbors = function(v) {
		var preds = this.predecessors(v);
		if (preds) return _.union(preds, this.successors(v));
	};
	Graph.prototype.isLeaf = function(v) {
		var neighbors;
		if (this.isDirected()) neighbors = this.successors(v);
		else neighbors = this.neighbors(v);
		return neighbors.length === 0;
	};
	Graph.prototype.filterNodes = function(filter) {
		var copy = new this.constructor({
			directed: this._isDirected,
			multigraph: this._isMultigraph,
			compound: this._isCompound
		});
		copy.setGraph(this.graph());
		var self = this;
		_.each(this._nodes, function(value, v) {
			if (filter(v)) copy.setNode(v, value);
		});
		_.each(this._edgeObjs, function(e) {
			if (copy.hasNode(e.v) && copy.hasNode(e.w)) copy.setEdge(e, self.edge(e));
		});
		var parents = {};
		function findParent(v) {
			var parent = self.parent(v);
			if (parent === void 0 || copy.hasNode(parent)) {
				parents[v] = parent;
				return parent;
			} else if (parent in parents) return parents[parent];
			else return findParent(parent);
		}
		if (this._isCompound) _.each(copy.nodes(), function(v) {
			copy.setParent(v, findParent(v));
		});
		return copy;
	};
	Graph.prototype.setDefaultEdgeLabel = function(newDefault) {
		if (!_.isFunction(newDefault)) newDefault = _.constant(newDefault);
		this._defaultEdgeLabelFn = newDefault;
		return this;
	};
	Graph.prototype.edgeCount = function() {
		return this._edgeCount;
	};
	Graph.prototype.edges = function() {
		return _.values(this._edgeObjs);
	};
	Graph.prototype.setPath = function(vs, value) {
		var self = this;
		var args = arguments;
		_.reduce(vs, function(v, w) {
			if (args.length > 1) self.setEdge(v, w, value);
			else self.setEdge(v, w);
			return w;
		});
		return this;
	};
	Graph.prototype.setEdge = function() {
		var v, w, name, value;
		var valueSpecified = false;
		var arg0 = arguments[0];
		if (typeof arg0 === "object" && arg0 !== null && "v" in arg0) {
			v = arg0.v;
			w = arg0.w;
			name = arg0.name;
			if (arguments.length === 2) {
				value = arguments[1];
				valueSpecified = true;
			}
		} else {
			v = arg0;
			w = arguments[1];
			name = arguments[3];
			if (arguments.length > 2) {
				value = arguments[2];
				valueSpecified = true;
			}
		}
		v = "" + v;
		w = "" + w;
		if (!_.isUndefined(name)) name = "" + name;
		var e = edgeArgsToId(this._isDirected, v, w, name);
		if (_.has(this._edgeLabels, e)) {
			if (valueSpecified) this._edgeLabels[e] = value;
			return this;
		}
		if (!_.isUndefined(name) && !this._isMultigraph) throw new Error("Cannot set a named edge when isMultigraph = false");
		this.setNode(v);
		this.setNode(w);
		this._edgeLabels[e] = valueSpecified ? value : this._defaultEdgeLabelFn(v, w, name);
		var edgeObj = edgeArgsToObj(this._isDirected, v, w, name);
		v = edgeObj.v;
		w = edgeObj.w;
		Object.freeze(edgeObj);
		this._edgeObjs[e] = edgeObj;
		incrementOrInitEntry(this._preds[w], v);
		incrementOrInitEntry(this._sucs[v], w);
		this._in[w][e] = edgeObj;
		this._out[v][e] = edgeObj;
		this._edgeCount++;
		return this;
	};
	Graph.prototype.edge = function(v, w, name) {
		var e = arguments.length === 1 ? edgeObjToId(this._isDirected, arguments[0]) : edgeArgsToId(this._isDirected, v, w, name);
		return this._edgeLabels[e];
	};
	Graph.prototype.hasEdge = function(v, w, name) {
		var e = arguments.length === 1 ? edgeObjToId(this._isDirected, arguments[0]) : edgeArgsToId(this._isDirected, v, w, name);
		return _.has(this._edgeLabels, e);
	};
	Graph.prototype.removeEdge = function(v, w, name) {
		var e = arguments.length === 1 ? edgeObjToId(this._isDirected, arguments[0]) : edgeArgsToId(this._isDirected, v, w, name);
		var edge = this._edgeObjs[e];
		if (edge) {
			v = edge.v;
			w = edge.w;
			delete this._edgeLabels[e];
			delete this._edgeObjs[e];
			decrementOrRemoveEntry(this._preds[w], v);
			decrementOrRemoveEntry(this._sucs[v], w);
			delete this._in[w][e];
			delete this._out[v][e];
			this._edgeCount--;
		}
		return this;
	};
	Graph.prototype.inEdges = function(v, u) {
		var inV = this._in[v];
		if (inV) {
			var edges = _.values(inV);
			if (!u) return edges;
			return _.filter(edges, function(edge) {
				return edge.v === u;
			});
		}
	};
	Graph.prototype.outEdges = function(v, w) {
		var outV = this._out[v];
		if (outV) {
			var edges = _.values(outV);
			if (!w) return edges;
			return _.filter(edges, function(edge) {
				return edge.w === w;
			});
		}
	};
	Graph.prototype.nodeEdges = function(v, w) {
		var inEdges = this.inEdges(v, w);
		if (inEdges) return inEdges.concat(this.outEdges(v, w));
	};
	function incrementOrInitEntry(map, k) {
		if (map[k]) map[k]++;
		else map[k] = 1;
	}
	function decrementOrRemoveEntry(map, k) {
		if (!--map[k]) delete map[k];
	}
	function edgeArgsToId(isDirected, v_, w_, name) {
		var v = "" + v_;
		var w = "" + w_;
		if (!isDirected && v > w) {
			var tmp = v;
			v = w;
			w = tmp;
		}
		return v + EDGE_KEY_DELIM + w + EDGE_KEY_DELIM + (_.isUndefined(name) ? DEFAULT_EDGE_NAME : name);
	}
	function edgeArgsToObj(isDirected, v_, w_, name) {
		var v = "" + v_;
		var w = "" + w_;
		if (!isDirected && v > w) {
			var tmp = v;
			v = w;
			w = tmp;
		}
		var edgeObj = {
			v,
			w
		};
		if (name) edgeObj.name = name;
		return edgeObj;
	}
	function edgeObjToId(isDirected, edgeObj) {
		return edgeArgsToId(isDirected, edgeObj.v, edgeObj.w, edgeObj.name);
	}
}));
// ../../node_modules/graphlib/lib/version.js
var require_version$1 = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = "2.1.8";
}));
// ../../node_modules/graphlib/lib/index.js
var require_lib = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = {
		Graph: require_graph(),
		version: require_version$1()
	};
}));
// ../../node_modules/graphlib/lib/json.js
var require_json = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	var Graph = require_graph();
	module.exports = {
		write,
		read
	};
	function write(g) {
		var json = {
			options: {
				directed: g.isDirected(),
				multigraph: g.isMultigraph(),
				compound: g.isCompound()
			},
			nodes: writeNodes(g),
			edges: writeEdges(g)
		};
		if (!_.isUndefined(g.graph())) json.value = _.clone(g.graph());
		return json;
	}
	function writeNodes(g) {
		return _.map(g.nodes(), function(v) {
			var nodeValue = g.node(v);
			var parent = g.parent(v);
			var node = { v };
			if (!_.isUndefined(nodeValue)) node.value = nodeValue;
			if (!_.isUndefined(parent)) node.parent = parent;
			return node;
		});
	}
	function writeEdges(g) {
		return _.map(g.edges(), function(e) {
			var edgeValue = g.edge(e);
			var edge = {
				v: e.v,
				w: e.w
			};
			if (!_.isUndefined(e.name)) edge.name = e.name;
			if (!_.isUndefined(edgeValue)) edge.value = edgeValue;
			return edge;
		});
	}
	function read(json) {
		var g = new Graph(json.options).setGraph(json.value);
		_.each(json.nodes, function(entry) {
			g.setNode(entry.v, entry.value);
			if (entry.parent) g.setParent(entry.v, entry.parent);
		});
		_.each(json.edges, function(entry) {
			g.setEdge({
				v: entry.v,
				w: entry.w,
				name: entry.name
			}, entry.value);
		});
		return g;
	}
}));
// ../../node_modules/graphlib/lib/alg/components.js
var require_components = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	module.exports = components;
	function components(g) {
		var visited = {};
		var cmpts = [];
		var cmpt;
		function dfs(v) {
			if (_.has(visited, v)) return;
			visited[v] = true;
			cmpt.push(v);
			_.each(g.successors(v), dfs);
			_.each(g.predecessors(v), dfs);
		}
		_.each(g.nodes(), function(v) {
			cmpt = [];
			dfs(v);
			if (cmpt.length) cmpts.push(cmpt);
		});
		return cmpts;
	}
}));
// ../../node_modules/graphlib/lib/data/priority-queue.js
var require_priority_queue = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	module.exports = PriorityQueue;
	/**
	* A min-priority queue data structure. This algorithm is derived from Cormen,
	* et al., "Introduction to Algorithms". The basic idea of a min-priority
	* queue is that you can efficiently (in O(1) time) get the smallest key in
	* the queue. Adding and removing elements takes O(log n) time. A key can
	* have its priority decreased in O(log n) time.
	*/
	function PriorityQueue() {
		this._arr = [];
		this._keyIndices = {};
	}
	/**
	* Returns the number of elements in the queue. Takes `O(1)` time.
	*/
	PriorityQueue.prototype.size = function() {
		return this._arr.length;
	};
	/**
	* Returns the keys that are in the queue. Takes `O(n)` time.
	*/
	PriorityQueue.prototype.keys = function() {
		return this._arr.map(function(x) {
			return x.key;
		});
	};
	/**
	* Returns `true` if **key** is in the queue and `false` if not.
	*/
	PriorityQueue.prototype.has = function(key) {
		return _.has(this._keyIndices, key);
	};
	/**
	* Returns the priority for **key**. If **key** is not present in the queue
	* then this function returns `undefined`. Takes `O(1)` time.
	*
	* @param {Object} key
	*/
	PriorityQueue.prototype.priority = function(key) {
		var index = this._keyIndices[key];
		if (index !== void 0) return this._arr[index].priority;
	};
	/**
	* Returns the key for the minimum element in this queue. If the queue is
	* empty this function throws an Error. Takes `O(1)` time.
	*/
	PriorityQueue.prototype.min = function() {
		if (this.size() === 0) throw new Error("Queue underflow");
		return this._arr[0].key;
	};
	/**
	* Inserts a new key into the priority queue. If the key already exists in
	* the queue this function returns `false`; otherwise it will return `true`.
	* Takes `O(n)` time.
	*
	* @param {Object} key the key to add
	* @param {Number} priority the initial priority for the key
	*/
	PriorityQueue.prototype.add = function(key, priority) {
		var keyIndices = this._keyIndices;
		key = String(key);
		if (!_.has(keyIndices, key)) {
			var arr = this._arr;
			var index = arr.length;
			keyIndices[key] = index;
			arr.push({
				key,
				priority
			});
			this._decrease(index);
			return true;
		}
		return false;
	};
	/**
	* Removes and returns the smallest key in the queue. Takes `O(log n)` time.
	*/
	PriorityQueue.prototype.removeMin = function() {
		this._swap(0, this._arr.length - 1);
		var min = this._arr.pop();
		delete this._keyIndices[min.key];
		this._heapify(0);
		return min.key;
	};
	/**
	* Decreases the priority for **key** to **priority**. If the new priority is
	* greater than the previous priority, this function will throw an Error.
	*
	* @param {Object} key the key for which to raise priority
	* @param {Number} priority the new priority for the key
	*/
	PriorityQueue.prototype.decrease = function(key, priority) {
		var index = this._keyIndices[key];
		if (priority > this._arr[index].priority) throw new Error("New priority is greater than current priority. Key: " + key + " Old: " + this._arr[index].priority + " New: " + priority);
		this._arr[index].priority = priority;
		this._decrease(index);
	};
	PriorityQueue.prototype._heapify = function(i) {
		var arr = this._arr;
		var l = 2 * i;
		var r = l + 1;
		var largest = i;
		if (l < arr.length) {
			largest = arr[l].priority < arr[largest].priority ? l : largest;
			if (r < arr.length) largest = arr[r].priority < arr[largest].priority ? r : largest;
			if (largest !== i) {
				this._swap(i, largest);
				this._heapify(largest);
			}
		}
	};
	PriorityQueue.prototype._decrease = function(index) {
		var arr = this._arr;
		var priority = arr[index].priority;
		var parent;
		while (index !== 0) {
			parent = index >> 1;
			if (arr[parent].priority < priority) break;
			this._swap(index, parent);
			index = parent;
		}
	};
	PriorityQueue.prototype._swap = function(i, j) {
		var arr = this._arr;
		var keyIndices = this._keyIndices;
		var origArrI = arr[i];
		var origArrJ = arr[j];
		arr[i] = origArrJ;
		arr[j] = origArrI;
		keyIndices[origArrJ.key] = i;
		keyIndices[origArrI.key] = j;
	};
}));
// ../../node_modules/graphlib/lib/alg/dijkstra.js
var require_dijkstra = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	var PriorityQueue = require_priority_queue();
	module.exports = dijkstra;
	var DEFAULT_WEIGHT_FUNC = _.constant(1);
	function dijkstra(g, source, weightFn, edgeFn) {
		return runDijkstra(g, String(source), weightFn || DEFAULT_WEIGHT_FUNC, edgeFn || function(v) {
			return g.outEdges(v);
		});
	}
	function runDijkstra(g, source, weightFn, edgeFn) {
		var results = {};
		var pq = new PriorityQueue();
		var v, vEntry;
		var updateNeighbors = function(edge) {
			var w = edge.v !== v ? edge.v : edge.w;
			var wEntry = results[w];
			var weight = weightFn(edge);
			var distance = vEntry.distance + weight;
			if (weight < 0) throw new Error("dijkstra does not allow negative edge weights. Bad edge: " + edge + " Weight: " + weight);
			if (distance < wEntry.distance) {
				wEntry.distance = distance;
				wEntry.predecessor = v;
				pq.decrease(w, distance);
			}
		};
		g.nodes().forEach(function(v) {
			var distance = v === source ? 0 : Number.POSITIVE_INFINITY;
			results[v] = { distance };
			pq.add(v, distance);
		});
		while (pq.size() > 0) {
			v = pq.removeMin();
			vEntry = results[v];
			if (vEntry.distance === Number.POSITIVE_INFINITY) break;
			edgeFn(v).forEach(updateNeighbors);
		}
		return results;
	}
}));
// ../../node_modules/graphlib/lib/alg/dijkstra-all.js
var require_dijkstra_all = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var dijkstra = require_dijkstra();
	var _ = require_lodash$1();
	module.exports = dijkstraAll;
	function dijkstraAll(g, weightFunc, edgeFunc) {
		return _.transform(g.nodes(), function(acc, v) {
			acc[v] = dijkstra(g, v, weightFunc, edgeFunc);
		}, {});
	}
}));
// ../../node_modules/graphlib/lib/alg/tarjan.js
var require_tarjan = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	module.exports = tarjan;
	function tarjan(g) {
		var index = 0;
		var stack = [];
		var visited = {};
		var results = [];
		function dfs(v) {
			var entry = visited[v] = {
				onStack: true,
				lowlink: index,
				index: index++
			};
			stack.push(v);
			g.successors(v).forEach(function(w) {
				if (!_.has(visited, w)) {
					dfs(w);
					entry.lowlink = Math.min(entry.lowlink, visited[w].lowlink);
				} else if (visited[w].onStack) entry.lowlink = Math.min(entry.lowlink, visited[w].index);
			});
			if (entry.lowlink === entry.index) {
				var cmpt = [];
				var w;
				do {
					w = stack.pop();
					visited[w].onStack = false;
					cmpt.push(w);
				} while (v !== w);
				results.push(cmpt);
			}
		}
		g.nodes().forEach(function(v) {
			if (!_.has(visited, v)) dfs(v);
		});
		return results;
	}
}));
// ../../node_modules/graphlib/lib/alg/find-cycles.js
var require_find_cycles = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	var tarjan = require_tarjan();
	module.exports = findCycles;
	function findCycles(g) {
		return _.filter(tarjan(g), function(cmpt) {
			return cmpt.length > 1 || cmpt.length === 1 && g.hasEdge(cmpt[0], cmpt[0]);
		});
	}
}));
// ../../node_modules/graphlib/lib/alg/floyd-warshall.js
var require_floyd_warshall = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	module.exports = floydWarshall;
	var DEFAULT_WEIGHT_FUNC = _.constant(1);
	function floydWarshall(g, weightFn, edgeFn) {
		return runFloydWarshall(g, weightFn || DEFAULT_WEIGHT_FUNC, edgeFn || function(v) {
			return g.outEdges(v);
		});
	}
	function runFloydWarshall(g, weightFn, edgeFn) {
		var results = {};
		var nodes = g.nodes();
		nodes.forEach(function(v) {
			results[v] = {};
			results[v][v] = { distance: 0 };
			nodes.forEach(function(w) {
				if (v !== w) results[v][w] = { distance: Number.POSITIVE_INFINITY };
			});
			edgeFn(v).forEach(function(edge) {
				var w = edge.v === v ? edge.w : edge.v;
				var d = weightFn(edge);
				results[v][w] = {
					distance: d,
					predecessor: v
				};
			});
		});
		nodes.forEach(function(k) {
			var rowK = results[k];
			nodes.forEach(function(i) {
				var rowI = results[i];
				nodes.forEach(function(j) {
					var ik = rowI[k];
					var kj = rowK[j];
					var ij = rowI[j];
					var altDistance = ik.distance + kj.distance;
					if (altDistance < ij.distance) {
						ij.distance = altDistance;
						ij.predecessor = kj.predecessor;
					}
				});
			});
		});
		return results;
	}
}));
// ../../node_modules/graphlib/lib/alg/topsort.js
var require_topsort = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	module.exports = topsort;
	topsort.CycleException = CycleException;
	function topsort(g) {
		var visited = {};
		var stack = {};
		var results = [];
		function visit(node) {
			if (_.has(stack, node)) throw new CycleException();
			if (!_.has(visited, node)) {
				stack[node] = true;
				visited[node] = true;
				_.each(g.predecessors(node), visit);
				delete stack[node];
				results.push(node);
			}
		}
		_.each(g.sinks(), visit);
		if (_.size(visited) !== g.nodeCount()) throw new CycleException();
		return results;
	}
	function CycleException() {}
	CycleException.prototype = /* @__PURE__ */ new Error();
}));
// ../../node_modules/graphlib/lib/alg/is-acyclic.js
var require_is_acyclic = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var topsort = require_topsort();
	module.exports = isAcyclic;
	function isAcyclic(g) {
		try {
			topsort(g);
		} catch (e) {
			if (e instanceof topsort.CycleException) return false;
			throw e;
		}
		return true;
	}
}));
// ../../node_modules/graphlib/lib/alg/dfs.js
var require_dfs = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	module.exports = dfs;
	function dfs(g, vs, order) {
		if (!_.isArray(vs)) vs = [vs];
		var navigation = (g.isDirected() ? g.successors : g.neighbors).bind(g);
		var acc = [];
		var visited = {};
		_.each(vs, function(v) {
			if (!g.hasNode(v)) throw new Error("Graph does not have node: " + v);
			doDfs(g, v, order === "post", visited, navigation, acc);
		});
		return acc;
	}
	function doDfs(g, v, postorder, visited, navigation, acc) {
		if (!_.has(visited, v)) {
			visited[v] = true;
			if (!postorder) acc.push(v);
			_.each(navigation(v), function(w) {
				doDfs(g, w, postorder, visited, navigation, acc);
			});
			if (postorder) acc.push(v);
		}
	}
}));
// ../../node_modules/graphlib/lib/alg/postorder.js
var require_postorder = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var dfs = require_dfs();
	module.exports = postorder;
	function postorder(g, vs) {
		return dfs(g, vs, "post");
	}
}));
// ../../node_modules/graphlib/lib/alg/preorder.js
var require_preorder = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var dfs = require_dfs();
	module.exports = preorder;
	function preorder(g, vs) {
		return dfs(g, vs, "pre");
	}
}));
// ../../node_modules/graphlib/lib/alg/prim.js
var require_prim = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash$1();
	var Graph = require_graph();
	var PriorityQueue = require_priority_queue();
	module.exports = prim;
	function prim(g, weightFunc) {
		var result = new Graph();
		var parents = {};
		var pq = new PriorityQueue();
		var v;
		function updateNeighbors(edge) {
			var w = edge.v === v ? edge.w : edge.v;
			var pri = pq.priority(w);
			if (pri !== void 0) {
				var edgeWeight = weightFunc(edge);
				if (edgeWeight < pri) {
					parents[w] = v;
					pq.decrease(w, edgeWeight);
				}
			}
		}
		if (g.nodeCount() === 0) return result;
		_.each(g.nodes(), function(v) {
			pq.add(v, Number.POSITIVE_INFINITY);
			result.setNode(v);
		});
		pq.decrease(g.nodes()[0], 0);
		var init = false;
		while (pq.size() > 0) {
			v = pq.removeMin();
			if (_.has(parents, v)) result.setEdge(v, parents[v]);
			else if (init) throw new Error("Input graph is not connected: " + g);
			else init = true;
			g.nodeEdges(v).forEach(updateNeighbors);
		}
		return result;
	}
}));
// ../../node_modules/graphlib/lib/alg/index.js
var require_alg = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = {
		components: require_components(),
		dijkstra: require_dijkstra(),
		dijkstraAll: require_dijkstra_all(),
		findCycles: require_find_cycles(),
		floydWarshall: require_floyd_warshall(),
		isAcyclic: require_is_acyclic(),
		postorder: require_postorder(),
		preorder: require_preorder(),
		prim: require_prim(),
		tarjan: require_tarjan(),
		topsort: require_topsort()
	};
}));
// ../../node_modules/graphlib/index.js
var require_graphlib$1 = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Copyright (c) 2014, Chris Pettitt
	* All rights reserved.
	*
	* Redistribution and use in source and binary forms, with or without
	* modification, are permitted provided that the following conditions are met:
	*
	* 1. Redistributions of source code must retain the above copyright notice, this
	* list of conditions and the following disclaimer.
	*
	* 2. Redistributions in binary form must reproduce the above copyright notice,
	* this list of conditions and the following disclaimer in the documentation
	* and/or other materials provided with the distribution.
	*
	* 3. Neither the name of the copyright holder nor the names of its contributors
	* may be used to endorse or promote products derived from this software without
	* specific prior written permission.
	*
	* THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND
	* ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
	* WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
	* DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
	* FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
	* DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
	* SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
	* CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
	* OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
	* OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
	*/
	var lib = require_lib();
	module.exports = {
		Graph: lib.Graph,
		json: require_json(),
		alg: require_alg(),
		version: lib.version
	};
}));
// ../../node_modules/dagre/lib/graphlib.js
var require_graphlib = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var graphlib;
	if (typeof __require === "function") try {
		graphlib = require_graphlib$1();
	} catch (e) {}
	if (!graphlib) graphlib = window.graphlib;
	module.exports = graphlib;
}));
// ../../node_modules/lodash/cloneDeep.js
var require_cloneDeep = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseClone = require__baseClone();
	/**
	* This method is like `_.clone` except that it recursively clones `value`.
	*
	* @static
	* @memberOf _
	* @since 1.0.0
	* @category Lang
	* @param {*} value The value to recursively clone.
	* @returns {*} Returns the deep cloned value.
	* @see _.clone
	* @example
	*
	* var objects = [{ 'a': 1 }, { 'b': 2 }];
	*
	* var deep = _.cloneDeep(objects);
	* console.log(deep[0] === objects[0]);
	* // => false
	*/
	function cloneDeep(value) {
		return baseClone(value, 5);
	}
	module.exports = cloneDeep;
}));
// ../../node_modules/lodash/_isIterateeCall.js
var require__isIterateeCall = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var eq = require_eq(), isArrayLike = require_isArrayLike(), isIndex = require__isIndex(), isObject = require_isObject();
	/**
	* Checks if the given arguments are from an iteratee call.
	*
	* @private
	* @param {*} value The potential iteratee value argument.
	* @param {*} index The potential iteratee index or key argument.
	* @param {*} object The potential iteratee object argument.
	* @returns {boolean} Returns `true` if the arguments are from an iteratee call,
	*  else `false`.
	*/
	function isIterateeCall(value, index, object) {
		if (!isObject(object)) return false;
		var type = typeof index;
		if (type == "number" ? isArrayLike(object) && isIndex(index, object.length) : type == "string" && index in object) return eq(object[index], value);
		return false;
	}
	module.exports = isIterateeCall;
}));
// ../../node_modules/lodash/defaults.js
var require_defaults = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseRest = require__baseRest(), eq = require_eq(), isIterateeCall = require__isIterateeCall(), keysIn = require_keysIn();
	/** Used for built-in method references. */
	var objectProto = Object.prototype;
	/** Used to check objects for own properties. */
	var hasOwnProperty = objectProto.hasOwnProperty;
	module.exports = baseRest(function(object, sources) {
		object = Object(object);
		var index = -1;
		var length = sources.length;
		var guard = length > 2 ? sources[2] : void 0;
		if (guard && isIterateeCall(sources[0], sources[1], guard)) length = 1;
		while (++index < length) {
			var source = sources[index];
			var props = keysIn(source);
			var propsIndex = -1;
			var propsLength = props.length;
			while (++propsIndex < propsLength) {
				var key = props[propsIndex];
				var value = object[key];
				if (value === void 0 || eq(value, objectProto[key]) && !hasOwnProperty.call(object, key)) object[key] = source[key];
			}
		}
		return object;
	});
}));
// ../../node_modules/lodash/_createFind.js
var require__createFind = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseIteratee = require__baseIteratee(), isArrayLike = require_isArrayLike(), keys = require_keys();
	/**
	* Creates a `_.find` or `_.findLast` function.
	*
	* @private
	* @param {Function} findIndexFunc The function to find the collection index.
	* @returns {Function} Returns the new find function.
	*/
	function createFind(findIndexFunc) {
		return function(collection, predicate, fromIndex) {
			var iterable = Object(collection);
			if (!isArrayLike(collection)) {
				var iteratee = baseIteratee(predicate, 3);
				collection = keys(collection);
				predicate = function(key) {
					return iteratee(iterable[key], key, iterable);
				};
			}
			var index = findIndexFunc(collection, predicate, fromIndex);
			return index > -1 ? iterable[iteratee ? collection[index] : index] : void 0;
		};
	}
	module.exports = createFind;
}));
// ../../node_modules/lodash/_trimmedEndIndex.js
var require__trimmedEndIndex = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/** Used to match a single whitespace character. */
	var reWhitespace = /\s/;
	/**
	* Used by `_.trim` and `_.trimEnd` to get the index of the last non-whitespace
	* character of `string`.
	*
	* @private
	* @param {string} string The string to inspect.
	* @returns {number} Returns the index of the last non-whitespace character.
	*/
	function trimmedEndIndex(string) {
		var index = string.length;
		while (index-- && reWhitespace.test(string.charAt(index)));
		return index;
	}
	module.exports = trimmedEndIndex;
}));
// ../../node_modules/lodash/_baseTrim.js
var require__baseTrim = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var trimmedEndIndex = require__trimmedEndIndex();
	/** Used to match leading whitespace. */
	var reTrimStart = /^\s+/;
	/**
	* The base implementation of `_.trim`.
	*
	* @private
	* @param {string} string The string to trim.
	* @returns {string} Returns the trimmed string.
	*/
	function baseTrim(string) {
		return string ? string.slice(0, trimmedEndIndex(string) + 1).replace(reTrimStart, "") : string;
	}
	module.exports = baseTrim;
}));
// ../../node_modules/lodash/toNumber.js
var require_toNumber = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseTrim = require__baseTrim(), isObject = require_isObject(), isSymbol = require_isSymbol();
	/** Used as references for various `Number` constants. */
	var NAN = NaN;
	/** Used to detect bad signed hexadecimal string values. */
	var reIsBadHex = /^[-+]0x[0-9a-f]+$/i;
	/** Used to detect binary string values. */
	var reIsBinary = /^0b[01]+$/i;
	/** Used to detect octal string values. */
	var reIsOctal = /^0o[0-7]+$/i;
	/** Built-in method references without a dependency on `root`. */
	var freeParseInt = parseInt;
	/**
	* Converts `value` to a number.
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Lang
	* @param {*} value The value to process.
	* @returns {number} Returns the number.
	* @example
	*
	* _.toNumber(3.2);
	* // => 3.2
	*
	* _.toNumber(Number.MIN_VALUE);
	* // => 5e-324
	*
	* _.toNumber(Infinity);
	* // => Infinity
	*
	* _.toNumber('3.2');
	* // => 3.2
	*/
	function toNumber(value) {
		if (typeof value == "number") return value;
		if (isSymbol(value)) return NAN;
		if (isObject(value)) {
			var other = typeof value.valueOf == "function" ? value.valueOf() : value;
			value = isObject(other) ? other + "" : other;
		}
		if (typeof value != "string") return value === 0 ? value : +value;
		value = baseTrim(value);
		var isBinary = reIsBinary.test(value);
		return isBinary || reIsOctal.test(value) ? freeParseInt(value.slice(2), isBinary ? 2 : 8) : reIsBadHex.test(value) ? NAN : +value;
	}
	module.exports = toNumber;
}));
// ../../node_modules/lodash/toFinite.js
var require_toFinite = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var toNumber = require_toNumber();
	/** Used as references for various `Number` constants. */
	var INFINITY = 1 / 0, MAX_INTEGER = 17976931348623157e292;
	/**
	* Converts `value` to a finite number.
	*
	* @static
	* @memberOf _
	* @since 4.12.0
	* @category Lang
	* @param {*} value The value to convert.
	* @returns {number} Returns the converted number.
	* @example
	*
	* _.toFinite(3.2);
	* // => 3.2
	*
	* _.toFinite(Number.MIN_VALUE);
	* // => 5e-324
	*
	* _.toFinite(Infinity);
	* // => 1.7976931348623157e+308
	*
	* _.toFinite('3.2');
	* // => 3.2
	*/
	function toFinite(value) {
		if (!value) return value === 0 ? value : 0;
		value = toNumber(value);
		if (value === INFINITY || value === -INFINITY) return (value < 0 ? -1 : 1) * MAX_INTEGER;
		return value === value ? value : 0;
	}
	module.exports = toFinite;
}));
// ../../node_modules/lodash/toInteger.js
var require_toInteger = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var toFinite = require_toFinite();
	/**
	* Converts `value` to an integer.
	*
	* **Note:** This method is loosely based on
	* [`ToInteger`](http://www.ecma-international.org/ecma-262/7.0/#sec-tointeger).
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Lang
	* @param {*} value The value to convert.
	* @returns {number} Returns the converted integer.
	* @example
	*
	* _.toInteger(3.2);
	* // => 3
	*
	* _.toInteger(Number.MIN_VALUE);
	* // => 0
	*
	* _.toInteger(Infinity);
	* // => 1.7976931348623157e+308
	*
	* _.toInteger('3.2');
	* // => 3
	*/
	function toInteger(value) {
		var result = toFinite(value), remainder = result % 1;
		return result === result ? remainder ? result - remainder : result : 0;
	}
	module.exports = toInteger;
}));
// ../../node_modules/lodash/findIndex.js
var require_findIndex = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseFindIndex = require__baseFindIndex(), baseIteratee = require__baseIteratee(), toInteger = require_toInteger();
	var nativeMax = Math.max;
	/**
	* This method is like `_.find` except that it returns the index of the first
	* element `predicate` returns truthy for instead of the element itself.
	*
	* @static
	* @memberOf _
	* @since 1.1.0
	* @category Array
	* @param {Array} array The array to inspect.
	* @param {Function} [predicate=_.identity] The function invoked per iteration.
	* @param {number} [fromIndex=0] The index to search from.
	* @returns {number} Returns the index of the found element, else `-1`.
	* @example
	*
	* var users = [
	*   { 'user': 'barney',  'active': false },
	*   { 'user': 'fred',    'active': false },
	*   { 'user': 'pebbles', 'active': true }
	* ];
	*
	* _.findIndex(users, function(o) { return o.user == 'barney'; });
	* // => 0
	*
	* // The `_.matches` iteratee shorthand.
	* _.findIndex(users, { 'user': 'fred', 'active': false });
	* // => 1
	*
	* // The `_.matchesProperty` iteratee shorthand.
	* _.findIndex(users, ['active', false]);
	* // => 0
	*
	* // The `_.property` iteratee shorthand.
	* _.findIndex(users, 'active');
	* // => 2
	*/
	function findIndex(array, predicate, fromIndex) {
		var length = array == null ? 0 : array.length;
		if (!length) return -1;
		var index = fromIndex == null ? 0 : toInteger(fromIndex);
		if (index < 0) index = nativeMax(length + index, 0);
		return baseFindIndex(array, baseIteratee(predicate, 3), index);
	}
	module.exports = findIndex;
}));
// ../../node_modules/lodash/find.js
var require_find = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__createFind()(require_findIndex());
}));
// ../../node_modules/lodash/flatten.js
var require_flatten = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseFlatten = require__baseFlatten();
	/**
	* Flattens `array` a single level deep.
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Array
	* @param {Array} array The array to flatten.
	* @returns {Array} Returns the new flattened array.
	* @example
	*
	* _.flatten([1, [2, [3, [4]], 5]]);
	* // => [1, 2, [3, [4]], 5]
	*/
	function flatten(array) {
		return (array == null ? 0 : array.length) ? baseFlatten(array, 1) : [];
	}
	module.exports = flatten;
}));
// ../../node_modules/lodash/forIn.js
var require_forIn = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseFor = require__baseFor(), castFunction = require__castFunction(), keysIn = require_keysIn();
	/**
	* Iterates over own and inherited enumerable string keyed properties of an
	* object and invokes `iteratee` for each property. The iteratee is invoked
	* with three arguments: (value, key, object). Iteratee functions may exit
	* iteration early by explicitly returning `false`.
	*
	* @static
	* @memberOf _
	* @since 0.3.0
	* @category Object
	* @param {Object} object The object to iterate over.
	* @param {Function} [iteratee=_.identity] The function invoked per iteration.
	* @returns {Object} Returns `object`.
	* @see _.forInRight
	* @example
	*
	* function Foo() {
	*   this.a = 1;
	*   this.b = 2;
	* }
	*
	* Foo.prototype.c = 3;
	*
	* _.forIn(new Foo, function(value, key) {
	*   console.log(key);
	* });
	* // => Logs 'a', 'b', then 'c' (iteration order is not guaranteed).
	*/
	function forIn(object, iteratee) {
		return object == null ? object : baseFor(object, castFunction(iteratee), keysIn);
	}
	module.exports = forIn;
}));
// ../../node_modules/lodash/last.js
var require_last = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Gets the last element of `array`.
	*
	* @static
	* @memberOf _
	* @since 0.1.0
	* @category Array
	* @param {Array} array The array to query.
	* @returns {*} Returns the last element of `array`.
	* @example
	*
	* _.last([1, 2, 3]);
	* // => 3
	*/
	function last(array) {
		var length = array == null ? 0 : array.length;
		return length ? array[length - 1] : void 0;
	}
	module.exports = last;
}));
// ../../node_modules/lodash/mapValues.js
var require_mapValues = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseAssignValue = require__baseAssignValue(), baseForOwn = require__baseForOwn(), baseIteratee = require__baseIteratee();
	/**
	* Creates an object with the same keys as `object` and values generated
	* by running each own enumerable string keyed property of `object` thru
	* `iteratee`. The iteratee is invoked with three arguments:
	* (value, key, object).
	*
	* @static
	* @memberOf _
	* @since 2.4.0
	* @category Object
	* @param {Object} object The object to iterate over.
	* @param {Function} [iteratee=_.identity] The function invoked per iteration.
	* @returns {Object} Returns the new mapped object.
	* @see _.mapKeys
	* @example
	*
	* var users = {
	*   'fred':    { 'user': 'fred',    'age': 40 },
	*   'pebbles': { 'user': 'pebbles', 'age': 1 }
	* };
	*
	* _.mapValues(users, function(o) { return o.age; });
	* // => { 'fred': 40, 'pebbles': 1 } (iteration order is not guaranteed)
	*
	* // The `_.property` iteratee shorthand.
	* _.mapValues(users, 'age');
	* // => { 'fred': 40, 'pebbles': 1 } (iteration order is not guaranteed)
	*/
	function mapValues(object, iteratee) {
		var result = {};
		iteratee = baseIteratee(iteratee, 3);
		baseForOwn(object, function(value, key, object) {
			baseAssignValue(result, key, iteratee(value, key, object));
		});
		return result;
	}
	module.exports = mapValues;
}));
// ../../node_modules/lodash/_baseExtremum.js
var require__baseExtremum = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isSymbol = require_isSymbol();
	/**
	* The base implementation of methods like `_.max` and `_.min` which accepts a
	* `comparator` to determine the extremum value.
	*
	* @private
	* @param {Array} array The array to iterate over.
	* @param {Function} iteratee The iteratee invoked per iteration.
	* @param {Function} comparator The comparator used to compare values.
	* @returns {*} Returns the extremum value.
	*/
	function baseExtremum(array, iteratee, comparator) {
		var index = -1, length = array.length;
		while (++index < length) {
			var value = array[index], current = iteratee(value);
			if (current != null && (computed === void 0 ? current === current && !isSymbol(current) : comparator(current, computed))) var computed = current, result = value;
		}
		return result;
	}
	module.exports = baseExtremum;
}));
// ../../node_modules/lodash/_baseGt.js
var require__baseGt = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.gt` which doesn't coerce arguments.
	*
	* @private
	* @param {*} value The value to compare.
	* @param {*} other The other value to compare.
	* @returns {boolean} Returns `true` if `value` is greater than `other`,
	*  else `false`.
	*/
	function baseGt(value, other) {
		return value > other;
	}
	module.exports = baseGt;
}));
// ../../node_modules/lodash/max.js
var require_max = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseExtremum = require__baseExtremum(), baseGt = require__baseGt(), identity = require_identity();
	/**
	* Computes the maximum value of `array`. If `array` is empty or falsey,
	* `undefined` is returned.
	*
	* @static
	* @since 0.1.0
	* @memberOf _
	* @category Math
	* @param {Array} array The array to iterate over.
	* @returns {*} Returns the maximum value.
	* @example
	*
	* _.max([4, 2, 8, 6]);
	* // => 8
	*
	* _.max([]);
	* // => undefined
	*/
	function max(array) {
		return array && array.length ? baseExtremum(array, identity, baseGt) : void 0;
	}
	module.exports = max;
}));
// ../../node_modules/lodash/_assignMergeValue.js
var require__assignMergeValue = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseAssignValue = require__baseAssignValue(), eq = require_eq();
	/**
	* This function is like `assignValue` except that it doesn't assign
	* `undefined` values.
	*
	* @private
	* @param {Object} object The object to modify.
	* @param {string} key The key of the property to assign.
	* @param {*} value The value to assign.
	*/
	function assignMergeValue(object, key, value) {
		if (value !== void 0 && !eq(object[key], value) || value === void 0 && !(key in object)) baseAssignValue(object, key, value);
	}
	module.exports = assignMergeValue;
}));
// ../../node_modules/lodash/isPlainObject.js
var require_isPlainObject = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGetTag = require__baseGetTag(), getPrototype = require__getPrototype(), isObjectLike = require_isObjectLike();
	/** `Object#toString` result references. */
	var objectTag = "[object Object]";
	/** Used for built-in method references. */
	var funcProto = Function.prototype, objectProto = Object.prototype;
	/** Used to resolve the decompiled source of functions. */
	var funcToString = funcProto.toString;
	/** Used to check objects for own properties. */
	var hasOwnProperty = objectProto.hasOwnProperty;
	/** Used to infer the `Object` constructor. */
	var objectCtorString = funcToString.call(Object);
	/**
	* Checks if `value` is a plain object, that is, an object created by the
	* `Object` constructor or one with a `[[Prototype]]` of `null`.
	*
	* @static
	* @memberOf _
	* @since 0.8.0
	* @category Lang
	* @param {*} value The value to check.
	* @returns {boolean} Returns `true` if `value` is a plain object, else `false`.
	* @example
	*
	* function Foo() {
	*   this.a = 1;
	* }
	*
	* _.isPlainObject(new Foo);
	* // => false
	*
	* _.isPlainObject([1, 2, 3]);
	* // => false
	*
	* _.isPlainObject({ 'x': 0, 'y': 0 });
	* // => true
	*
	* _.isPlainObject(Object.create(null));
	* // => true
	*/
	function isPlainObject(value) {
		if (!isObjectLike(value) || baseGetTag(value) != objectTag) return false;
		var proto = getPrototype(value);
		if (proto === null) return true;
		var Ctor = hasOwnProperty.call(proto, "constructor") && proto.constructor;
		return typeof Ctor == "function" && Ctor instanceof Ctor && funcToString.call(Ctor) == objectCtorString;
	}
	module.exports = isPlainObject;
}));
// ../../node_modules/lodash/_safeGet.js
var require__safeGet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* Gets the value at `key`, unless `key` is "__proto__" or "constructor".
	*
	* @private
	* @param {Object} object The object to query.
	* @param {string} key The key of the property to get.
	* @returns {*} Returns the property value.
	*/
	function safeGet(object, key) {
		if (key === "constructor" && typeof object[key] === "function") return;
		if (key == "__proto__") return;
		return object[key];
	}
	module.exports = safeGet;
}));
// ../../node_modules/lodash/toPlainObject.js
var require_toPlainObject = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var copyObject = require__copyObject(), keysIn = require_keysIn();
	/**
	* Converts `value` to a plain object flattening inherited enumerable string
	* keyed properties of `value` to own properties of the plain object.
	*
	* @static
	* @memberOf _
	* @since 3.0.0
	* @category Lang
	* @param {*} value The value to convert.
	* @returns {Object} Returns the converted plain object.
	* @example
	*
	* function Foo() {
	*   this.b = 2;
	* }
	*
	* Foo.prototype.c = 3;
	*
	* _.assign({ 'a': 1 }, new Foo);
	* // => { 'a': 1, 'b': 2 }
	*
	* _.assign({ 'a': 1 }, _.toPlainObject(new Foo));
	* // => { 'a': 1, 'b': 2, 'c': 3 }
	*/
	function toPlainObject(value) {
		return copyObject(value, keysIn(value));
	}
	module.exports = toPlainObject;
}));
// ../../node_modules/lodash/_baseMergeDeep.js
var require__baseMergeDeep = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var assignMergeValue = require__assignMergeValue(), cloneBuffer = require__cloneBuffer(), cloneTypedArray = require__cloneTypedArray(), copyArray = require__copyArray(), initCloneObject = require__initCloneObject(), isArguments = require_isArguments(), isArray = require_isArray(), isArrayLikeObject = require_isArrayLikeObject(), isBuffer = require_isBuffer(), isFunction = require_isFunction(), isObject = require_isObject(), isPlainObject = require_isPlainObject(), isTypedArray = require_isTypedArray(), safeGet = require__safeGet(), toPlainObject = require_toPlainObject();
	/**
	* A specialized version of `baseMerge` for arrays and objects which performs
	* deep merges and tracks traversed objects enabling objects with circular
	* references to be merged.
	*
	* @private
	* @param {Object} object The destination object.
	* @param {Object} source The source object.
	* @param {string} key The key of the value to merge.
	* @param {number} srcIndex The index of `source`.
	* @param {Function} mergeFunc The function to merge values.
	* @param {Function} [customizer] The function to customize assigned values.
	* @param {Object} [stack] Tracks traversed source values and their merged
	*  counterparts.
	*/
	function baseMergeDeep(object, source, key, srcIndex, mergeFunc, customizer, stack) {
		var objValue = safeGet(object, key), srcValue = safeGet(source, key), stacked = stack.get(srcValue);
		if (stacked) {
			assignMergeValue(object, key, stacked);
			return;
		}
		var newValue = customizer ? customizer(objValue, srcValue, key + "", object, source, stack) : void 0;
		var isCommon = newValue === void 0;
		if (isCommon) {
			var isArr = isArray(srcValue), isBuff = !isArr && isBuffer(srcValue), isTyped = !isArr && !isBuff && isTypedArray(srcValue);
			newValue = srcValue;
			if (isArr || isBuff || isTyped) {
				if (isArray(objValue)) newValue = objValue;
				else if (isArrayLikeObject(objValue)) newValue = copyArray(objValue);
				else if (isBuff) {
					isCommon = false;
					newValue = cloneBuffer(srcValue, true);
				} else if (isTyped) {
					isCommon = false;
					newValue = cloneTypedArray(srcValue, true);
				} else newValue = [];
			} else if (isPlainObject(srcValue) || isArguments(srcValue)) {
				newValue = objValue;
				if (isArguments(objValue)) newValue = toPlainObject(objValue);
				else if (!isObject(objValue) || isFunction(objValue)) newValue = initCloneObject(srcValue);
			} else isCommon = false;
		}
		if (isCommon) {
			stack.set(srcValue, newValue);
			mergeFunc(newValue, srcValue, srcIndex, customizer, stack);
			stack["delete"](srcValue);
		}
		assignMergeValue(object, key, newValue);
	}
	module.exports = baseMergeDeep;
}));
// ../../node_modules/lodash/_baseMerge.js
var require__baseMerge = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var Stack = require__Stack(), assignMergeValue = require__assignMergeValue(), baseFor = require__baseFor(), baseMergeDeep = require__baseMergeDeep(), isObject = require_isObject(), keysIn = require_keysIn(), safeGet = require__safeGet();
	/**
	* The base implementation of `_.merge` without support for multiple sources.
	*
	* @private
	* @param {Object} object The destination object.
	* @param {Object} source The source object.
	* @param {number} srcIndex The index of `source`.
	* @param {Function} [customizer] The function to customize merged values.
	* @param {Object} [stack] Tracks traversed source values and their merged
	*  counterparts.
	*/
	function baseMerge(object, source, srcIndex, customizer, stack) {
		if (object === source) return;
		baseFor(source, function(srcValue, key) {
			stack || (stack = new Stack());
			if (isObject(srcValue)) baseMergeDeep(object, source, key, srcIndex, baseMerge, customizer, stack);
			else {
				var newValue = customizer ? customizer(safeGet(object, key), srcValue, key + "", object, source, stack) : void 0;
				if (newValue === void 0) newValue = srcValue;
				assignMergeValue(object, key, newValue);
			}
		}, keysIn);
	}
	module.exports = baseMerge;
}));
// ../../node_modules/lodash/_createAssigner.js
var require__createAssigner = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseRest = require__baseRest(), isIterateeCall = require__isIterateeCall();
	/**
	* Creates a function like `_.assign`.
	*
	* @private
	* @param {Function} assigner The function to assign values.
	* @returns {Function} Returns the new assigner function.
	*/
	function createAssigner(assigner) {
		return baseRest(function(object, sources) {
			var index = -1, length = sources.length, customizer = length > 1 ? sources[length - 1] : void 0, guard = length > 2 ? sources[2] : void 0;
			customizer = assigner.length > 3 && typeof customizer == "function" ? (length--, customizer) : void 0;
			if (guard && isIterateeCall(sources[0], sources[1], guard)) {
				customizer = length < 3 ? void 0 : customizer;
				length = 1;
			}
			object = Object(object);
			while (++index < length) {
				var source = sources[index];
				if (source) assigner(object, source, index, customizer);
			}
			return object;
		});
	}
	module.exports = createAssigner;
}));
// ../../node_modules/lodash/merge.js
var require_merge = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseMerge = require__baseMerge();
	module.exports = require__createAssigner()(function(object, source, srcIndex) {
		baseMerge(object, source, srcIndex);
	});
}));
// ../../node_modules/lodash/_baseLt.js
var require__baseLt = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.lt` which doesn't coerce arguments.
	*
	* @private
	* @param {*} value The value to compare.
	* @param {*} other The other value to compare.
	* @returns {boolean} Returns `true` if `value` is less than `other`,
	*  else `false`.
	*/
	function baseLt(value, other) {
		return value < other;
	}
	module.exports = baseLt;
}));
// ../../node_modules/lodash/min.js
var require_min = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseExtremum = require__baseExtremum(), baseLt = require__baseLt(), identity = require_identity();
	/**
	* Computes the minimum value of `array`. If `array` is empty or falsey,
	* `undefined` is returned.
	*
	* @static
	* @since 0.1.0
	* @memberOf _
	* @category Math
	* @param {Array} array The array to iterate over.
	* @returns {*} Returns the minimum value.
	* @example
	*
	* _.min([4, 2, 8, 6]);
	* // => 2
	*
	* _.min([]);
	* // => undefined
	*/
	function min(array) {
		return array && array.length ? baseExtremum(array, identity, baseLt) : void 0;
	}
	module.exports = min;
}));
// ../../node_modules/lodash/minBy.js
var require_minBy = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseExtremum = require__baseExtremum(), baseIteratee = require__baseIteratee(), baseLt = require__baseLt();
	/**
	* This method is like `_.min` except that it accepts `iteratee` which is
	* invoked for each element in `array` to generate the criterion by which
	* the value is ranked. The iteratee is invoked with one argument: (value).
	*
	* @static
	* @memberOf _
	* @since 4.0.0
	* @category Math
	* @param {Array} array The array to iterate over.
	* @param {Function} [iteratee=_.identity] The iteratee invoked per element.
	* @returns {*} Returns the minimum value.
	* @example
	*
	* var objects = [{ 'n': 1 }, { 'n': 2 }];
	*
	* _.minBy(objects, function(o) { return o.n; });
	* // => { 'n': 1 }
	*
	* // The `_.property` iteratee shorthand.
	* _.minBy(objects, 'n');
	* // => { 'n': 1 }
	*/
	function minBy(array, iteratee) {
		return array && array.length ? baseExtremum(array, baseIteratee(iteratee, 2), baseLt) : void 0;
	}
	module.exports = minBy;
}));
// ../../node_modules/lodash/now.js
var require_now = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var root = require__root();
	/**
	* Gets the timestamp of the number of milliseconds that have elapsed since
	* the Unix epoch (1 January 1970 00:00:00 UTC).
	*
	* @static
	* @memberOf _
	* @since 2.4.0
	* @category Date
	* @returns {number} Returns the timestamp.
	* @example
	*
	* _.defer(function(stamp) {
	*   console.log(_.now() - stamp);
	* }, _.now());
	* // => Logs the number of milliseconds it took for the deferred invocation.
	*/
	var now = function() {
		return root.Date.now();
	};
	module.exports = now;
}));
// ../../node_modules/lodash/_baseSet.js
var require__baseSet = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var assignValue = require__assignValue(), castPath = require__castPath(), isIndex = require__isIndex(), isObject = require_isObject(), toKey = require__toKey();
	/**
	* The base implementation of `_.set`.
	*
	* @private
	* @param {Object} object The object to modify.
	* @param {Array|string} path The path of the property to set.
	* @param {*} value The value to set.
	* @param {Function} [customizer] The function to customize path creation.
	* @returns {Object} Returns `object`.
	*/
	function baseSet(object, path, value, customizer) {
		if (!isObject(object)) return object;
		path = castPath(path, object);
		var index = -1, length = path.length, lastIndex = length - 1, nested = object;
		while (nested != null && ++index < length) {
			var key = toKey(path[index]), newValue = value;
			if (key === "__proto__" || key === "constructor" || key === "prototype") return object;
			if (index != lastIndex) {
				var objValue = nested[key];
				newValue = customizer ? customizer(objValue, key, nested) : void 0;
				if (newValue === void 0) newValue = isObject(objValue) ? objValue : isIndex(path[index + 1]) ? [] : {};
			}
			assignValue(nested, key, newValue);
			nested = nested[key];
		}
		return object;
	}
	module.exports = baseSet;
}));
// ../../node_modules/lodash/_basePickBy.js
var require__basePickBy = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseGet = require__baseGet(), baseSet = require__baseSet(), castPath = require__castPath();
	/**
	* The base implementation of  `_.pickBy` without support for iteratee shorthands.
	*
	* @private
	* @param {Object} object The source object.
	* @param {string[]} paths The property paths to pick.
	* @param {Function} predicate The function invoked per property.
	* @returns {Object} Returns the new object.
	*/
	function basePickBy(object, paths, predicate) {
		var index = -1, length = paths.length, result = {};
		while (++index < length) {
			var path = paths[index], value = baseGet(object, path);
			if (predicate(value, path)) baseSet(result, castPath(path, object), value);
		}
		return result;
	}
	module.exports = basePickBy;
}));
// ../../node_modules/lodash/_basePick.js
var require__basePick = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var basePickBy = require__basePickBy(), hasIn = require_hasIn();
	/**
	* The base implementation of `_.pick` without support for individual
	* property identifiers.
	*
	* @private
	* @param {Object} object The source object.
	* @param {string[]} paths The property paths to pick.
	* @returns {Object} Returns the new object.
	*/
	function basePick(object, paths) {
		return basePickBy(object, paths, function(value, path) {
			return hasIn(object, path);
		});
	}
	module.exports = basePick;
}));
// ../../node_modules/lodash/_flatRest.js
var require__flatRest = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var flatten = require_flatten(), overRest = require__overRest(), setToString = require__setToString();
	/**
	* A specialized version of `baseRest` which flattens the rest array.
	*
	* @private
	* @param {Function} func The function to apply a rest parameter to.
	* @returns {Function} Returns the new function.
	*/
	function flatRest(func) {
		return setToString(overRest(func, void 0, flatten), func + "");
	}
	module.exports = flatRest;
}));
// ../../node_modules/lodash/pick.js
var require_pick = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var basePick = require__basePick();
	module.exports = require__flatRest()(function(object, paths) {
		return object == null ? {} : basePick(object, paths);
	});
}));
// ../../node_modules/lodash/_baseRange.js
var require__baseRange = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var nativeCeil = Math.ceil, nativeMax = Math.max;
	/**
	* The base implementation of `_.range` and `_.rangeRight` which doesn't
	* coerce arguments.
	*
	* @private
	* @param {number} start The start of the range.
	* @param {number} end The end of the range.
	* @param {number} step The value to increment or decrement by.
	* @param {boolean} [fromRight] Specify iterating from right to left.
	* @returns {Array} Returns the range of numbers.
	*/
	function baseRange(start, end, step, fromRight) {
		var index = -1, length = nativeMax(nativeCeil((end - start) / (step || 1)), 0), result = Array(length);
		while (length--) {
			result[fromRight ? length : ++index] = start;
			start += step;
		}
		return result;
	}
	module.exports = baseRange;
}));
// ../../node_modules/lodash/_createRange.js
var require__createRange = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseRange = require__baseRange(), isIterateeCall = require__isIterateeCall(), toFinite = require_toFinite();
	/**
	* Creates a `_.range` or `_.rangeRight` function.
	*
	* @private
	* @param {boolean} [fromRight] Specify iterating from right to left.
	* @returns {Function} Returns the new range function.
	*/
	function createRange(fromRight) {
		return function(start, end, step) {
			if (step && typeof step != "number" && isIterateeCall(start, end, step)) end = step = void 0;
			start = toFinite(start);
			if (end === void 0) {
				end = start;
				start = 0;
			} else end = toFinite(end);
			step = step === void 0 ? start < end ? 1 : -1 : toFinite(step);
			return baseRange(start, end, step, fromRight);
		};
	}
	module.exports = createRange;
}));
// ../../node_modules/lodash/range.js
var require_range = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = require__createRange()();
}));
// ../../node_modules/lodash/_baseSortBy.js
var require__baseSortBy = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* The base implementation of `_.sortBy` which uses `comparer` to define the
	* sort order of `array` and replaces criteria objects with their corresponding
	* values.
	*
	* @private
	* @param {Array} array The array to sort.
	* @param {Function} comparer The function to define sort order.
	* @returns {Array} Returns `array`.
	*/
	function baseSortBy(array, comparer) {
		var length = array.length;
		array.sort(comparer);
		while (length--) array[length] = array[length].value;
		return array;
	}
	module.exports = baseSortBy;
}));
// ../../node_modules/lodash/_compareAscending.js
var require__compareAscending = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var isSymbol = require_isSymbol();
	/**
	* Compares values to sort them in ascending order.
	*
	* @private
	* @param {*} value The value to compare.
	* @param {*} other The other value to compare.
	* @returns {number} Returns the sort order indicator for `value`.
	*/
	function compareAscending(value, other) {
		if (value !== other) {
			var valIsDefined = value !== void 0, valIsNull = value === null, valIsReflexive = value === value, valIsSymbol = isSymbol(value);
			var othIsDefined = other !== void 0, othIsNull = other === null, othIsReflexive = other === other, othIsSymbol = isSymbol(other);
			if (!othIsNull && !othIsSymbol && !valIsSymbol && value > other || valIsSymbol && othIsDefined && othIsReflexive && !othIsNull && !othIsSymbol || valIsNull && othIsDefined && othIsReflexive || !valIsDefined && othIsReflexive || !valIsReflexive) return 1;
			if (!valIsNull && !valIsSymbol && !othIsSymbol && value < other || othIsSymbol && valIsDefined && valIsReflexive && !valIsNull && !valIsSymbol || othIsNull && valIsDefined && valIsReflexive || !othIsDefined && valIsReflexive || !othIsReflexive) return -1;
		}
		return 0;
	}
	module.exports = compareAscending;
}));
// ../../node_modules/lodash/_compareMultiple.js
var require__compareMultiple = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var compareAscending = require__compareAscending();
	/**
	* Used by `_.orderBy` to compare multiple properties of a value to another
	* and stable sort them.
	*
	* If `orders` is unspecified, all values are sorted in ascending order. Otherwise,
	* specify an order of "desc" for descending or "asc" for ascending sort order
	* of corresponding values.
	*
	* @private
	* @param {Object} object The object to compare.
	* @param {Object} other The other object to compare.
	* @param {boolean[]|string[]} orders The order to sort by for each property.
	* @returns {number} Returns the sort order indicator for `object`.
	*/
	function compareMultiple(object, other, orders) {
		var index = -1, objCriteria = object.criteria, othCriteria = other.criteria, length = objCriteria.length, ordersLength = orders.length;
		while (++index < length) {
			var result = compareAscending(objCriteria[index], othCriteria[index]);
			if (result) {
				if (index >= ordersLength) return result;
				return result * (orders[index] == "desc" ? -1 : 1);
			}
		}
		return object.index - other.index;
	}
	module.exports = compareMultiple;
}));
// ../../node_modules/lodash/_baseOrderBy.js
var require__baseOrderBy = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var arrayMap = require__arrayMap(), baseGet = require__baseGet(), baseIteratee = require__baseIteratee(), baseMap = require__baseMap(), baseSortBy = require__baseSortBy(), baseUnary = require__baseUnary(), compareMultiple = require__compareMultiple(), identity = require_identity(), isArray = require_isArray();
	/**
	* The base implementation of `_.orderBy` without param guards.
	*
	* @private
	* @param {Array|Object} collection The collection to iterate over.
	* @param {Function[]|Object[]|string[]} iteratees The iteratees to sort by.
	* @param {string[]} orders The sort orders of `iteratees`.
	* @returns {Array} Returns the new sorted array.
	*/
	function baseOrderBy(collection, iteratees, orders) {
		if (iteratees.length) iteratees = arrayMap(iteratees, function(iteratee) {
			if (isArray(iteratee)) return function(value) {
				return baseGet(value, iteratee.length === 1 ? iteratee[0] : iteratee);
			};
			return iteratee;
		});
		else iteratees = [identity];
		var index = -1;
		iteratees = arrayMap(iteratees, baseUnary(baseIteratee));
		return baseSortBy(baseMap(collection, function(value, key, collection) {
			return {
				"criteria": arrayMap(iteratees, function(iteratee) {
					return iteratee(value);
				}),
				"index": ++index,
				"value": value
			};
		}), function(object, other) {
			return compareMultiple(object, other, orders);
		});
	}
	module.exports = baseOrderBy;
}));
// ../../node_modules/lodash/sortBy.js
var require_sortBy = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var baseFlatten = require__baseFlatten(), baseOrderBy = require__baseOrderBy(), baseRest = require__baseRest(), isIterateeCall = require__isIterateeCall();
	module.exports = baseRest(function(collection, iteratees) {
		if (collection == null) return [];
		var length = iteratees.length;
		if (length > 1 && isIterateeCall(collection, iteratees[0], iteratees[1])) iteratees = [];
		else if (length > 2 && isIterateeCall(iteratees[0], iteratees[1], iteratees[2])) iteratees = [iteratees[0]];
		return baseOrderBy(collection, baseFlatten(iteratees, 1), []);
	});
}));
// ../../node_modules/lodash/uniqueId.js
var require_uniqueId = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var toString = require_toString();
	/** Used to generate unique IDs. */
	var idCounter = 0;
	/**
	* Generates a unique ID. If `prefix` is given, the ID is appended to it.
	*
	* @static
	* @since 0.1.0
	* @memberOf _
	* @category Util
	* @param {string} [prefix=''] The value to prefix the ID with.
	* @returns {string} Returns the unique ID.
	* @example
	*
	* _.uniqueId('contact_');
	* // => 'contact_104'
	*
	* _.uniqueId();
	* // => '105'
	*/
	function uniqueId(prefix) {
		var id = ++idCounter;
		return toString(prefix) + id;
	}
	module.exports = uniqueId;
}));
// ../../node_modules/lodash/_baseZipObject.js
var require__baseZipObject = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	/**
	* This base implementation of `_.zipObject` which assigns values using `assignFunc`.
	*
	* @private
	* @param {Array} props The property identifiers.
	* @param {Array} values The property values.
	* @param {Function} assignFunc The function to assign values.
	* @returns {Object} Returns the new object.
	*/
	function baseZipObject(props, values, assignFunc) {
		var index = -1, length = props.length, valsLength = values.length, result = {};
		while (++index < length) {
			var value = index < valsLength ? values[index] : void 0;
			assignFunc(result, props[index], value);
		}
		return result;
	}
	module.exports = baseZipObject;
}));
// ../../node_modules/lodash/zipObject.js
var require_zipObject = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var assignValue = require__assignValue(), baseZipObject = require__baseZipObject();
	/**
	* This method is like `_.fromPairs` except that it accepts two arrays,
	* one of property identifiers and one of corresponding values.
	*
	* @static
	* @memberOf _
	* @since 0.4.0
	* @category Array
	* @param {Array} [props=[]] The property identifiers.
	* @param {Array} [values=[]] The property values.
	* @returns {Object} Returns the new object.
	* @example
	*
	* _.zipObject(['a', 'b'], [1, 2]);
	* // => { 'a': 1, 'b': 2 }
	*/
	function zipObject(props, values) {
		return baseZipObject(props || [], values || [], assignValue);
	}
	module.exports = zipObject;
}));
// ../../node_modules/dagre/lib/lodash.js
var require_lodash = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var lodash;
	if (typeof __require === "function") try {
		lodash = {
			cloneDeep: require_cloneDeep(),
			constant: require_constant(),
			defaults: require_defaults(),
			each: require_each(),
			filter: require_filter(),
			find: require_find(),
			flatten: require_flatten(),
			forEach: require_forEach(),
			forIn: require_forIn(),
			has: require_has(),
			isUndefined: require_isUndefined(),
			last: require_last(),
			map: require_map(),
			mapValues: require_mapValues(),
			max: require_max(),
			merge: require_merge(),
			min: require_min(),
			minBy: require_minBy(),
			now: require_now(),
			pick: require_pick(),
			range: require_range(),
			reduce: require_reduce(),
			sortBy: require_sortBy(),
			uniqueId: require_uniqueId(),
			values: require_values(),
			zipObject: require_zipObject()
		};
	} catch (e) {}
	if (!lodash) lodash = window._;
	module.exports = lodash;
}));
// ../../node_modules/dagre/lib/data/list.js
var require_list = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = List;
	function List() {
		var sentinel = {};
		sentinel._next = sentinel._prev = sentinel;
		this._sentinel = sentinel;
	}
	List.prototype.dequeue = function() {
		var sentinel = this._sentinel;
		var entry = sentinel._prev;
		if (entry !== sentinel) {
			unlink(entry);
			return entry;
		}
	};
	List.prototype.enqueue = function(entry) {
		var sentinel = this._sentinel;
		if (entry._prev && entry._next) unlink(entry);
		entry._next = sentinel._next;
		sentinel._next._prev = entry;
		sentinel._next = entry;
		entry._prev = sentinel;
	};
	List.prototype.toString = function() {
		var strs = [];
		var sentinel = this._sentinel;
		var curr = sentinel._prev;
		while (curr !== sentinel) {
			strs.push(JSON.stringify(curr, filterOutLinks));
			curr = curr._prev;
		}
		return "[" + strs.join(", ") + "]";
	};
	function unlink(entry) {
		entry._prev._next = entry._next;
		entry._next._prev = entry._prev;
		delete entry._next;
		delete entry._prev;
	}
	function filterOutLinks(k, v) {
		if (k !== "_next" && k !== "_prev") return v;
	}
}));
// ../../node_modules/dagre/lib/greedy-fas.js
var require_greedy_fas = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var Graph = require_graphlib().Graph;
	var List = require_list();
	module.exports = greedyFAS;
	var DEFAULT_WEIGHT_FN = _.constant(1);
	function greedyFAS(g, weightFn) {
		if (g.nodeCount() <= 1) return [];
		var state = buildState(g, weightFn || DEFAULT_WEIGHT_FN);
		var results = doGreedyFAS(state.graph, state.buckets, state.zeroIdx);
		return _.flatten(_.map(results, function(e) {
			return g.outEdges(e.v, e.w);
		}), true);
	}
	function doGreedyFAS(g, buckets, zeroIdx) {
		var results = [];
		var sources = buckets[buckets.length - 1];
		var sinks = buckets[0];
		var entry;
		while (g.nodeCount()) {
			while (entry = sinks.dequeue()) removeNode(g, buckets, zeroIdx, entry);
			while (entry = sources.dequeue()) removeNode(g, buckets, zeroIdx, entry);
			if (g.nodeCount()) for (var i = buckets.length - 2; i > 0; --i) {
				entry = buckets[i].dequeue();
				if (entry) {
					results = results.concat(removeNode(g, buckets, zeroIdx, entry, true));
					break;
				}
			}
		}
		return results;
	}
	function removeNode(g, buckets, zeroIdx, entry, collectPredecessors) {
		var results = collectPredecessors ? [] : void 0;
		_.forEach(g.inEdges(entry.v), function(edge) {
			var weight = g.edge(edge);
			var uEntry = g.node(edge.v);
			if (collectPredecessors) results.push({
				v: edge.v,
				w: edge.w
			});
			uEntry.out -= weight;
			assignBucket(buckets, zeroIdx, uEntry);
		});
		_.forEach(g.outEdges(entry.v), function(edge) {
			var weight = g.edge(edge);
			var w = edge.w;
			var wEntry = g.node(w);
			wEntry["in"] -= weight;
			assignBucket(buckets, zeroIdx, wEntry);
		});
		g.removeNode(entry.v);
		return results;
	}
	function buildState(g, weightFn) {
		var fasGraph = new Graph();
		var maxIn = 0;
		var maxOut = 0;
		_.forEach(g.nodes(), function(v) {
			fasGraph.setNode(v, {
				v,
				"in": 0,
				out: 0
			});
		});
		_.forEach(g.edges(), function(e) {
			var prevWeight = fasGraph.edge(e.v, e.w) || 0;
			var weight = weightFn(e);
			var edgeWeight = prevWeight + weight;
			fasGraph.setEdge(e.v, e.w, edgeWeight);
			maxOut = Math.max(maxOut, fasGraph.node(e.v).out += weight);
			maxIn = Math.max(maxIn, fasGraph.node(e.w)["in"] += weight);
		});
		var buckets = _.range(maxOut + maxIn + 3).map(function() {
			return new List();
		});
		var zeroIdx = maxIn + 1;
		_.forEach(fasGraph.nodes(), function(v) {
			assignBucket(buckets, zeroIdx, fasGraph.node(v));
		});
		return {
			graph: fasGraph,
			buckets,
			zeroIdx
		};
	}
	function assignBucket(buckets, zeroIdx, entry) {
		if (!entry.out) buckets[0].enqueue(entry);
		else if (!entry["in"]) buckets[buckets.length - 1].enqueue(entry);
		else buckets[entry.out - entry["in"] + zeroIdx].enqueue(entry);
	}
}));
// ../../node_modules/dagre/lib/acyclic.js
var require_acyclic = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var greedyFAS = require_greedy_fas();
	module.exports = {
		run,
		undo
	};
	function run(g) {
		var fas = g.graph().acyclicer === "greedy" ? greedyFAS(g, weightFn(g)) : dfsFAS(g);
		_.forEach(fas, function(e) {
			var label = g.edge(e);
			g.removeEdge(e);
			label.forwardName = e.name;
			label.reversed = true;
			g.setEdge(e.w, e.v, label, _.uniqueId("rev"));
		});
		function weightFn(g) {
			return function(e) {
				return g.edge(e).weight;
			};
		}
	}
	function dfsFAS(g) {
		var fas = [];
		var stack = {};
		var visited = {};
		function dfs(v) {
			if (_.has(visited, v)) return;
			visited[v] = true;
			stack[v] = true;
			_.forEach(g.outEdges(v), function(e) {
				if (_.has(stack, e.w)) fas.push(e);
				else dfs(e.w);
			});
			delete stack[v];
		}
		_.forEach(g.nodes(), dfs);
		return fas;
	}
	function undo(g) {
		_.forEach(g.edges(), function(e) {
			var label = g.edge(e);
			if (label.reversed) {
				g.removeEdge(e);
				var forwardName = label.forwardName;
				delete label.reversed;
				delete label.forwardName;
				g.setEdge(e.w, e.v, label, forwardName);
			}
		});
	}
}));
// ../../node_modules/dagre/lib/util.js
var require_util$1 = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var Graph = require_graphlib().Graph;
	module.exports = {
		addDummyNode,
		simplify,
		asNonCompoundGraph,
		successorWeights,
		predecessorWeights,
		intersectRect,
		buildLayerMatrix,
		normalizeRanks,
		removeEmptyRanks,
		addBorderNode,
		maxRank,
		partition,
		time,
		notime
	};
	function addDummyNode(g, type, attrs, name) {
		var v;
		do
			v = _.uniqueId(name);
		while (g.hasNode(v));
		attrs.dummy = type;
		g.setNode(v, attrs);
		return v;
	}
	function simplify(g) {
		var simplified = new Graph().setGraph(g.graph());
		_.forEach(g.nodes(), function(v) {
			simplified.setNode(v, g.node(v));
		});
		_.forEach(g.edges(), function(e) {
			var simpleLabel = simplified.edge(e.v, e.w) || {
				weight: 0,
				minlen: 1
			};
			var label = g.edge(e);
			simplified.setEdge(e.v, e.w, {
				weight: simpleLabel.weight + label.weight,
				minlen: Math.max(simpleLabel.minlen, label.minlen)
			});
		});
		return simplified;
	}
	function asNonCompoundGraph(g) {
		var simplified = new Graph({ multigraph: g.isMultigraph() }).setGraph(g.graph());
		_.forEach(g.nodes(), function(v) {
			if (!g.children(v).length) simplified.setNode(v, g.node(v));
		});
		_.forEach(g.edges(), function(e) {
			simplified.setEdge(e, g.edge(e));
		});
		return simplified;
	}
	function successorWeights(g) {
		var weightMap = _.map(g.nodes(), function(v) {
			var sucs = {};
			_.forEach(g.outEdges(v), function(e) {
				sucs[e.w] = (sucs[e.w] || 0) + g.edge(e).weight;
			});
			return sucs;
		});
		return _.zipObject(g.nodes(), weightMap);
	}
	function predecessorWeights(g) {
		var weightMap = _.map(g.nodes(), function(v) {
			var preds = {};
			_.forEach(g.inEdges(v), function(e) {
				preds[e.v] = (preds[e.v] || 0) + g.edge(e).weight;
			});
			return preds;
		});
		return _.zipObject(g.nodes(), weightMap);
	}
	function intersectRect(rect, point) {
		var x = rect.x;
		var y = rect.y;
		var dx = point.x - x;
		var dy = point.y - y;
		var w = rect.width / 2;
		var h = rect.height / 2;
		if (!dx && !dy) throw new Error("Not possible to find intersection inside of the rectangle");
		var sx, sy;
		if (Math.abs(dy) * w > Math.abs(dx) * h) {
			if (dy < 0) h = -h;
			sx = h * dx / dy;
			sy = h;
		} else {
			if (dx < 0) w = -w;
			sx = w;
			sy = w * dy / dx;
		}
		return {
			x: x + sx,
			y: y + sy
		};
	}
	function buildLayerMatrix(g) {
		var layering = _.map(_.range(maxRank(g) + 1), function() {
			return [];
		});
		_.forEach(g.nodes(), function(v) {
			var node = g.node(v);
			var rank = node.rank;
			if (!_.isUndefined(rank)) layering[rank][node.order] = v;
		});
		return layering;
	}
	function normalizeRanks(g) {
		var min = _.min(_.map(g.nodes(), function(v) {
			return g.node(v).rank;
		}));
		_.forEach(g.nodes(), function(v) {
			var node = g.node(v);
			if (_.has(node, "rank")) node.rank -= min;
		});
	}
	function removeEmptyRanks(g) {
		var offset = _.min(_.map(g.nodes(), function(v) {
			return g.node(v).rank;
		}));
		var layers = [];
		_.forEach(g.nodes(), function(v) {
			var rank = g.node(v).rank - offset;
			if (!layers[rank]) layers[rank] = [];
			layers[rank].push(v);
		});
		var delta = 0;
		var nodeRankFactor = g.graph().nodeRankFactor;
		_.forEach(layers, function(vs, i) {
			if (_.isUndefined(vs) && i % nodeRankFactor !== 0) --delta;
			else if (delta) _.forEach(vs, function(v) {
				g.node(v).rank += delta;
			});
		});
	}
	function addBorderNode(g, prefix, rank, order) {
		var node = {
			width: 0,
			height: 0
		};
		if (arguments.length >= 4) {
			node.rank = rank;
			node.order = order;
		}
		return addDummyNode(g, "border", node, prefix);
	}
	function maxRank(g) {
		return _.max(_.map(g.nodes(), function(v) {
			var rank = g.node(v).rank;
			if (!_.isUndefined(rank)) return rank;
		}));
	}
	function partition(collection, fn) {
		var result = {
			lhs: [],
			rhs: []
		};
		_.forEach(collection, function(value) {
			if (fn(value)) result.lhs.push(value);
			else result.rhs.push(value);
		});
		return result;
	}
	function time(name, fn) {
		var start = _.now();
		try {
			return fn();
		} finally {
			console.log(name + " time: " + (_.now() - start) + "ms");
		}
	}
	function notime(name, fn) {
		return fn();
	}
}));
// ../../node_modules/dagre/lib/normalize.js
var require_normalize = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var util = require_util$1();
	module.exports = {
		run,
		undo
	};
	function run(g) {
		g.graph().dummyChains = [];
		_.forEach(g.edges(), function(edge) {
			normalizeEdge(g, edge);
		});
	}
	function normalizeEdge(g, e) {
		var v = e.v;
		var vRank = g.node(v).rank;
		var w = e.w;
		var wRank = g.node(w).rank;
		var name = e.name;
		var edgeLabel = g.edge(e);
		var labelRank = edgeLabel.labelRank;
		if (wRank === vRank + 1) return;
		g.removeEdge(e);
		var dummy, attrs, i = 0;
		for (++vRank; vRank < wRank; ++i, ++vRank) {
			edgeLabel.points = [];
			attrs = {
				width: 0,
				height: 0,
				edgeLabel,
				edgeObj: e,
				rank: vRank
			};
			dummy = util.addDummyNode(g, "edge", attrs, "_d");
			if (vRank === labelRank) {
				attrs.width = edgeLabel.width;
				attrs.height = edgeLabel.height;
				attrs.dummy = "edge-label";
				attrs.labelpos = edgeLabel.labelpos;
			}
			g.setEdge(v, dummy, { weight: edgeLabel.weight }, name);
			if (i === 0) g.graph().dummyChains.push(dummy);
			v = dummy;
		}
		g.setEdge(v, w, { weight: edgeLabel.weight }, name);
	}
	function undo(g) {
		_.forEach(g.graph().dummyChains, function(v) {
			var node = g.node(v);
			var origLabel = node.edgeLabel;
			var w;
			g.setEdge(node.edgeObj, origLabel);
			while (node.dummy) {
				w = g.successors(v)[0];
				g.removeNode(v);
				origLabel.points.push({
					x: node.x,
					y: node.y
				});
				if (node.dummy === "edge-label") {
					origLabel.x = node.x;
					origLabel.y = node.y;
					origLabel.width = node.width;
					origLabel.height = node.height;
				}
				v = w;
				node = g.node(v);
			}
		});
	}
}));
// ../../node_modules/dagre/lib/rank/util.js
var require_util = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	module.exports = {
		longestPath,
		slack
	};
	function longestPath(g) {
		var visited = {};
		function dfs(v) {
			var label = g.node(v);
			if (_.has(visited, v)) return label.rank;
			visited[v] = true;
			var rank = _.min(_.map(g.outEdges(v), function(e) {
				return dfs(e.w) - g.edge(e).minlen;
			}));
			if (rank === Number.POSITIVE_INFINITY || rank === void 0 || rank === null) rank = 0;
			return label.rank = rank;
		}
		_.forEach(g.sources(), dfs);
	}
	function slack(g, e) {
		return g.node(e.w).rank - g.node(e.v).rank - g.edge(e).minlen;
	}
}));
// ../../node_modules/dagre/lib/rank/feasible-tree.js
var require_feasible_tree = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var Graph = require_graphlib().Graph;
	var slack = require_util().slack;
	module.exports = feasibleTree;
	function feasibleTree(g) {
		var t = new Graph({ directed: false });
		var start = g.nodes()[0];
		var size = g.nodeCount();
		t.setNode(start, {});
		var edge, delta;
		while (tightTree(t, g) < size) {
			edge = findMinSlackEdge(t, g);
			delta = t.hasNode(edge.v) ? slack(g, edge) : -slack(g, edge);
			shiftRanks(t, g, delta);
		}
		return t;
	}
	function tightTree(t, g) {
		function dfs(v) {
			_.forEach(g.nodeEdges(v), function(e) {
				var edgeV = e.v, w = v === edgeV ? e.w : edgeV;
				if (!t.hasNode(w) && !slack(g, e)) {
					t.setNode(w, {});
					t.setEdge(v, w, {});
					dfs(w);
				}
			});
		}
		_.forEach(t.nodes(), dfs);
		return t.nodeCount();
	}
	function findMinSlackEdge(t, g) {
		return _.minBy(g.edges(), function(e) {
			if (t.hasNode(e.v) !== t.hasNode(e.w)) return slack(g, e);
		});
	}
	function shiftRanks(t, g, delta) {
		_.forEach(t.nodes(), function(v) {
			g.node(v).rank += delta;
		});
	}
}));
// ../../node_modules/dagre/lib/rank/network-simplex.js
var require_network_simplex = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var feasibleTree = require_feasible_tree();
	var slack = require_util().slack;
	var initRank = require_util().longestPath;
	var preorder = require_graphlib().alg.preorder;
	var postorder = require_graphlib().alg.postorder;
	var simplify = require_util$1().simplify;
	module.exports = networkSimplex;
	networkSimplex.initLowLimValues = initLowLimValues;
	networkSimplex.initCutValues = initCutValues;
	networkSimplex.calcCutValue = calcCutValue;
	networkSimplex.leaveEdge = leaveEdge;
	networkSimplex.enterEdge = enterEdge;
	networkSimplex.exchangeEdges = exchangeEdges;
	function networkSimplex(g) {
		g = simplify(g);
		initRank(g);
		var t = feasibleTree(g);
		initLowLimValues(t);
		initCutValues(t, g);
		var e, f;
		while (e = leaveEdge(t)) {
			f = enterEdge(t, g, e);
			exchangeEdges(t, g, e, f);
		}
	}
	function initCutValues(t, g) {
		var vs = postorder(t, t.nodes());
		vs = vs.slice(0, vs.length - 1);
		_.forEach(vs, function(v) {
			assignCutValue(t, g, v);
		});
	}
	function assignCutValue(t, g, child) {
		var parent = t.node(child).parent;
		t.edge(child, parent).cutvalue = calcCutValue(t, g, child);
	}
	function calcCutValue(t, g, child) {
		var parent = t.node(child).parent;
		var childIsTail = true;
		var graphEdge = g.edge(child, parent);
		var cutValue = 0;
		if (!graphEdge) {
			childIsTail = false;
			graphEdge = g.edge(parent, child);
		}
		cutValue = graphEdge.weight;
		_.forEach(g.nodeEdges(child), function(e) {
			var isOutEdge = e.v === child, other = isOutEdge ? e.w : e.v;
			if (other !== parent) {
				var pointsToHead = isOutEdge === childIsTail, otherWeight = g.edge(e).weight;
				cutValue += pointsToHead ? otherWeight : -otherWeight;
				if (isTreeEdge(t, child, other)) {
					var otherCutValue = t.edge(child, other).cutvalue;
					cutValue += pointsToHead ? -otherCutValue : otherCutValue;
				}
			}
		});
		return cutValue;
	}
	function initLowLimValues(tree, root) {
		if (arguments.length < 2) root = tree.nodes()[0];
		dfsAssignLowLim(tree, {}, 1, root);
	}
	function dfsAssignLowLim(tree, visited, nextLim, v, parent) {
		var low = nextLim;
		var label = tree.node(v);
		visited[v] = true;
		_.forEach(tree.neighbors(v), function(w) {
			if (!_.has(visited, w)) nextLim = dfsAssignLowLim(tree, visited, nextLim, w, v);
		});
		label.low = low;
		label.lim = nextLim++;
		if (parent) label.parent = parent;
		else delete label.parent;
		return nextLim;
	}
	function leaveEdge(tree) {
		return _.find(tree.edges(), function(e) {
			return tree.edge(e).cutvalue < 0;
		});
	}
	function enterEdge(t, g, edge) {
		var v = edge.v;
		var w = edge.w;
		if (!g.hasEdge(v, w)) {
			v = edge.w;
			w = edge.v;
		}
		var vLabel = t.node(v);
		var wLabel = t.node(w);
		var tailLabel = vLabel;
		var flip = false;
		if (vLabel.lim > wLabel.lim) {
			tailLabel = wLabel;
			flip = true;
		}
		var candidates = _.filter(g.edges(), function(edge) {
			return flip === isDescendant(t, t.node(edge.v), tailLabel) && flip !== isDescendant(t, t.node(edge.w), tailLabel);
		});
		return _.minBy(candidates, function(edge) {
			return slack(g, edge);
		});
	}
	function exchangeEdges(t, g, e, f) {
		var v = e.v;
		var w = e.w;
		t.removeEdge(v, w);
		t.setEdge(f.v, f.w, {});
		initLowLimValues(t);
		initCutValues(t, g);
		updateRanks(t, g);
	}
	function updateRanks(t, g) {
		var vs = preorder(t, _.find(t.nodes(), function(v) {
			return !g.node(v).parent;
		}));
		vs = vs.slice(1);
		_.forEach(vs, function(v) {
			var parent = t.node(v).parent, edge = g.edge(v, parent), flipped = false;
			if (!edge) {
				edge = g.edge(parent, v);
				flipped = true;
			}
			g.node(v).rank = g.node(parent).rank + (flipped ? edge.minlen : -edge.minlen);
		});
	}
	function isTreeEdge(tree, u, v) {
		return tree.hasEdge(u, v);
	}
	function isDescendant(tree, vLabel, rootLabel) {
		return rootLabel.low <= vLabel.lim && vLabel.lim <= rootLabel.lim;
	}
}));
// ../../node_modules/dagre/lib/rank/index.js
var require_rank = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var longestPath = require_util().longestPath;
	var feasibleTree = require_feasible_tree();
	var networkSimplex = require_network_simplex();
	module.exports = rank;
	function rank(g) {
		switch (g.graph().ranker) {
			case "network-simplex":
				networkSimplexRanker(g);
				break;
			case "tight-tree":
				tightTreeRanker(g);
				break;
			case "longest-path":
				longestPathRanker(g);
				break;
			default: networkSimplexRanker(g);
		}
	}
	var longestPathRanker = longestPath;
	function tightTreeRanker(g) {
		longestPath(g);
		feasibleTree(g);
	}
	function networkSimplexRanker(g) {
		networkSimplex(g);
	}
}));
// ../../node_modules/dagre/lib/parent-dummy-chains.js
var require_parent_dummy_chains = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	module.exports = parentDummyChains;
	function parentDummyChains(g) {
		var postorderNums = postorder(g);
		_.forEach(g.graph().dummyChains, function(v) {
			var node = g.node(v);
			var edgeObj = node.edgeObj;
			var pathData = findPath(g, postorderNums, edgeObj.v, edgeObj.w);
			var path = pathData.path;
			var lca = pathData.lca;
			var pathIdx = 0;
			var pathV = path[pathIdx];
			var ascending = true;
			while (v !== edgeObj.w) {
				node = g.node(v);
				if (ascending) {
					while ((pathV = path[pathIdx]) !== lca && g.node(pathV).maxRank < node.rank) pathIdx++;
					if (pathV === lca) ascending = false;
				}
				if (!ascending) {
					while (pathIdx < path.length - 1 && g.node(pathV = path[pathIdx + 1]).minRank <= node.rank) pathIdx++;
					pathV = path[pathIdx];
				}
				g.setParent(v, pathV);
				v = g.successors(v)[0];
			}
		});
	}
	function findPath(g, postorderNums, v, w) {
		var vPath = [];
		var wPath = [];
		var low = Math.min(postorderNums[v].low, postorderNums[w].low);
		var lim = Math.max(postorderNums[v].lim, postorderNums[w].lim);
		var parent;
		var lca;
		parent = v;
		do {
			parent = g.parent(parent);
			vPath.push(parent);
		} while (parent && (postorderNums[parent].low > low || lim > postorderNums[parent].lim));
		lca = parent;
		parent = w;
		while ((parent = g.parent(parent)) !== lca) wPath.push(parent);
		return {
			path: vPath.concat(wPath.reverse()),
			lca
		};
	}
	function postorder(g) {
		var result = {};
		var lim = 0;
		function dfs(v) {
			var low = lim;
			_.forEach(g.children(v), dfs);
			result[v] = {
				low,
				lim: lim++
			};
		}
		_.forEach(g.children(), dfs);
		return result;
	}
}));
// ../../node_modules/dagre/lib/nesting-graph.js
var require_nesting_graph = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var util = require_util$1();
	module.exports = {
		run,
		cleanup
	};
	function run(g) {
		var root = util.addDummyNode(g, "root", {}, "_root");
		var depths = treeDepths(g);
		var height = _.max(_.values(depths)) - 1;
		var nodeSep = 2 * height + 1;
		g.graph().nestingRoot = root;
		_.forEach(g.edges(), function(e) {
			g.edge(e).minlen *= nodeSep;
		});
		var weight = sumWeights(g) + 1;
		_.forEach(g.children(), function(child) {
			dfs(g, root, nodeSep, weight, height, depths, child);
		});
		g.graph().nodeRankFactor = nodeSep;
	}
	function dfs(g, root, nodeSep, weight, height, depths, v) {
		var children = g.children(v);
		if (!children.length) {
			if (v !== root) g.setEdge(root, v, {
				weight: 0,
				minlen: nodeSep
			});
			return;
		}
		var top = util.addBorderNode(g, "_bt");
		var bottom = util.addBorderNode(g, "_bb");
		var label = g.node(v);
		g.setParent(top, v);
		label.borderTop = top;
		g.setParent(bottom, v);
		label.borderBottom = bottom;
		_.forEach(children, function(child) {
			dfs(g, root, nodeSep, weight, height, depths, child);
			var childNode = g.node(child);
			var childTop = childNode.borderTop ? childNode.borderTop : child;
			var childBottom = childNode.borderBottom ? childNode.borderBottom : child;
			var thisWeight = childNode.borderTop ? weight : 2 * weight;
			var minlen = childTop !== childBottom ? 1 : height - depths[v] + 1;
			g.setEdge(top, childTop, {
				weight: thisWeight,
				minlen,
				nestingEdge: true
			});
			g.setEdge(childBottom, bottom, {
				weight: thisWeight,
				minlen,
				nestingEdge: true
			});
		});
		if (!g.parent(v)) g.setEdge(root, top, {
			weight: 0,
			minlen: height + depths[v]
		});
	}
	function treeDepths(g) {
		var depths = {};
		function dfs(v, depth) {
			var children = g.children(v);
			if (children && children.length) _.forEach(children, function(child) {
				dfs(child, depth + 1);
			});
			depths[v] = depth;
		}
		_.forEach(g.children(), function(v) {
			dfs(v, 1);
		});
		return depths;
	}
	function sumWeights(g) {
		return _.reduce(g.edges(), function(acc, e) {
			return acc + g.edge(e).weight;
		}, 0);
	}
	function cleanup(g) {
		var graphLabel = g.graph();
		g.removeNode(graphLabel.nestingRoot);
		delete graphLabel.nestingRoot;
		_.forEach(g.edges(), function(e) {
			if (g.edge(e).nestingEdge) g.removeEdge(e);
		});
	}
}));
// ../../node_modules/dagre/lib/add-border-segments.js
var require_add_border_segments = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var util = require_util$1();
	module.exports = addBorderSegments;
	function addBorderSegments(g) {
		function dfs(v) {
			var children = g.children(v);
			var node = g.node(v);
			if (children.length) _.forEach(children, dfs);
			if (_.has(node, "minRank")) {
				node.borderLeft = [];
				node.borderRight = [];
				for (var rank = node.minRank, maxRank = node.maxRank + 1; rank < maxRank; ++rank) {
					addBorderNode(g, "borderLeft", "_bl", v, node, rank);
					addBorderNode(g, "borderRight", "_br", v, node, rank);
				}
			}
		}
		_.forEach(g.children(), dfs);
	}
	function addBorderNode(g, prop, prefix, sg, sgNode, rank) {
		var label = {
			width: 0,
			height: 0,
			rank,
			borderType: prop
		};
		var prev = sgNode[prop][rank - 1];
		var curr = util.addDummyNode(g, "border", label, prefix);
		sgNode[prop][rank] = curr;
		g.setParent(curr, sg);
		if (prev) g.setEdge(prev, curr, { weight: 1 });
	}
}));
// ../../node_modules/dagre/lib/coordinate-system.js
var require_coordinate_system = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	module.exports = {
		adjust,
		undo
	};
	function adjust(g) {
		var rankDir = g.graph().rankdir.toLowerCase();
		if (rankDir === "lr" || rankDir === "rl") swapWidthHeight(g);
	}
	function undo(g) {
		var rankDir = g.graph().rankdir.toLowerCase();
		if (rankDir === "bt" || rankDir === "rl") reverseY(g);
		if (rankDir === "lr" || rankDir === "rl") {
			swapXY(g);
			swapWidthHeight(g);
		}
	}
	function swapWidthHeight(g) {
		_.forEach(g.nodes(), function(v) {
			swapWidthHeightOne(g.node(v));
		});
		_.forEach(g.edges(), function(e) {
			swapWidthHeightOne(g.edge(e));
		});
	}
	function swapWidthHeightOne(attrs) {
		var w = attrs.width;
		attrs.width = attrs.height;
		attrs.height = w;
	}
	function reverseY(g) {
		_.forEach(g.nodes(), function(v) {
			reverseYOne(g.node(v));
		});
		_.forEach(g.edges(), function(e) {
			var edge = g.edge(e);
			_.forEach(edge.points, reverseYOne);
			if (_.has(edge, "y")) reverseYOne(edge);
		});
	}
	function reverseYOne(attrs) {
		attrs.y = -attrs.y;
	}
	function swapXY(g) {
		_.forEach(g.nodes(), function(v) {
			swapXYOne(g.node(v));
		});
		_.forEach(g.edges(), function(e) {
			var edge = g.edge(e);
			_.forEach(edge.points, swapXYOne);
			if (_.has(edge, "x")) swapXYOne(edge);
		});
	}
	function swapXYOne(attrs) {
		var x = attrs.x;
		attrs.x = attrs.y;
		attrs.y = x;
	}
}));
// ../../node_modules/dagre/lib/order/init-order.js
var require_init_order = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	module.exports = initOrder;
	function initOrder(g) {
		var visited = {};
		var simpleNodes = _.filter(g.nodes(), function(v) {
			return !g.children(v).length;
		});
		var maxRank = _.max(_.map(simpleNodes, function(v) {
			return g.node(v).rank;
		}));
		var layers = _.map(_.range(maxRank + 1), function() {
			return [];
		});
		function dfs(v) {
			if (_.has(visited, v)) return;
			visited[v] = true;
			layers[g.node(v).rank].push(v);
			_.forEach(g.successors(v), dfs);
		}
		var orderedVs = _.sortBy(simpleNodes, function(v) {
			return g.node(v).rank;
		});
		_.forEach(orderedVs, dfs);
		return layers;
	}
}));
// ../../node_modules/dagre/lib/order/cross-count.js
var require_cross_count = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	module.exports = crossCount;
	function crossCount(g, layering) {
		var cc = 0;
		for (var i = 1; i < layering.length; ++i) cc += twoLayerCrossCount(g, layering[i - 1], layering[i]);
		return cc;
	}
	function twoLayerCrossCount(g, northLayer, southLayer) {
		var southPos = _.zipObject(southLayer, _.map(southLayer, function(v, i) {
			return i;
		}));
		var southEntries = _.flatten(_.map(northLayer, function(v) {
			return _.sortBy(_.map(g.outEdges(v), function(e) {
				return {
					pos: southPos[e.w],
					weight: g.edge(e).weight
				};
			}), "pos");
		}), true);
		var firstIndex = 1;
		while (firstIndex < southLayer.length) firstIndex <<= 1;
		var treeSize = 2 * firstIndex - 1;
		firstIndex -= 1;
		var tree = _.map(new Array(treeSize), function() {
			return 0;
		});
		var cc = 0;
		_.forEach(southEntries.forEach(function(entry) {
			var index = entry.pos + firstIndex;
			tree[index] += entry.weight;
			var weightSum = 0;
			while (index > 0) {
				if (index % 2) weightSum += tree[index + 1];
				index = index - 1 >> 1;
				tree[index] += entry.weight;
			}
			cc += entry.weight * weightSum;
		}));
		return cc;
	}
}));
// ../../node_modules/dagre/lib/order/barycenter.js
var require_barycenter = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	module.exports = barycenter;
	function barycenter(g, movable) {
		return _.map(movable, function(v) {
			var inV = g.inEdges(v);
			if (!inV.length) return { v };
			else {
				var result = _.reduce(inV, function(acc, e) {
					var edge = g.edge(e), nodeU = g.node(e.v);
					return {
						sum: acc.sum + edge.weight * nodeU.order,
						weight: acc.weight + edge.weight
					};
				}, {
					sum: 0,
					weight: 0
				});
				return {
					v,
					barycenter: result.sum / result.weight,
					weight: result.weight
				};
			}
		});
	}
}));
// ../../node_modules/dagre/lib/order/resolve-conflicts.js
var require_resolve_conflicts = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	module.exports = resolveConflicts;
	function resolveConflicts(entries, cg) {
		var mappedEntries = {};
		_.forEach(entries, function(entry, i) {
			var tmp = mappedEntries[entry.v] = {
				indegree: 0,
				"in": [],
				out: [],
				vs: [entry.v],
				i
			};
			if (!_.isUndefined(entry.barycenter)) {
				tmp.barycenter = entry.barycenter;
				tmp.weight = entry.weight;
			}
		});
		_.forEach(cg.edges(), function(e) {
			var entryV = mappedEntries[e.v];
			var entryW = mappedEntries[e.w];
			if (!_.isUndefined(entryV) && !_.isUndefined(entryW)) {
				entryW.indegree++;
				entryV.out.push(mappedEntries[e.w]);
			}
		});
		return doResolveConflicts(_.filter(mappedEntries, function(entry) {
			return !entry.indegree;
		}));
	}
	function doResolveConflicts(sourceSet) {
		var entries = [];
		function handleIn(vEntry) {
			return function(uEntry) {
				if (uEntry.merged) return;
				if (_.isUndefined(uEntry.barycenter) || _.isUndefined(vEntry.barycenter) || uEntry.barycenter >= vEntry.barycenter) mergeEntries(vEntry, uEntry);
			};
		}
		function handleOut(vEntry) {
			return function(wEntry) {
				wEntry["in"].push(vEntry);
				if (--wEntry.indegree === 0) sourceSet.push(wEntry);
			};
		}
		while (sourceSet.length) {
			var entry = sourceSet.pop();
			entries.push(entry);
			_.forEach(entry["in"].reverse(), handleIn(entry));
			_.forEach(entry.out, handleOut(entry));
		}
		return _.map(_.filter(entries, function(entry) {
			return !entry.merged;
		}), function(entry) {
			return _.pick(entry, [
				"vs",
				"i",
				"barycenter",
				"weight"
			]);
		});
	}
	function mergeEntries(target, source) {
		var sum = 0;
		var weight = 0;
		if (target.weight) {
			sum += target.barycenter * target.weight;
			weight += target.weight;
		}
		if (source.weight) {
			sum += source.barycenter * source.weight;
			weight += source.weight;
		}
		target.vs = source.vs.concat(target.vs);
		target.barycenter = sum / weight;
		target.weight = weight;
		target.i = Math.min(source.i, target.i);
		source.merged = true;
	}
}));
// ../../node_modules/dagre/lib/order/sort.js
var require_sort = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var util = require_util$1();
	module.exports = sort;
	function sort(entries, biasRight) {
		var parts = util.partition(entries, function(entry) {
			return _.has(entry, "barycenter");
		});
		var sortable = parts.lhs, unsortable = _.sortBy(parts.rhs, function(entry) {
			return -entry.i;
		}), vs = [], sum = 0, weight = 0, vsIndex = 0;
		sortable.sort(compareWithBias(!!biasRight));
		vsIndex = consumeUnsortable(vs, unsortable, vsIndex);
		_.forEach(sortable, function(entry) {
			vsIndex += entry.vs.length;
			vs.push(entry.vs);
			sum += entry.barycenter * entry.weight;
			weight += entry.weight;
			vsIndex = consumeUnsortable(vs, unsortable, vsIndex);
		});
		var result = { vs: _.flatten(vs, true) };
		if (weight) {
			result.barycenter = sum / weight;
			result.weight = weight;
		}
		return result;
	}
	function consumeUnsortable(vs, unsortable, index) {
		var last;
		while (unsortable.length && (last = _.last(unsortable)).i <= index) {
			unsortable.pop();
			vs.push(last.vs);
			index++;
		}
		return index;
	}
	function compareWithBias(bias) {
		return function(entryV, entryW) {
			if (entryV.barycenter < entryW.barycenter) return -1;
			else if (entryV.barycenter > entryW.barycenter) return 1;
			return !bias ? entryV.i - entryW.i : entryW.i - entryV.i;
		};
	}
}));
// ../../node_modules/dagre/lib/order/sort-subgraph.js
var require_sort_subgraph = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var barycenter = require_barycenter();
	var resolveConflicts = require_resolve_conflicts();
	var sort = require_sort();
	module.exports = sortSubgraph;
	function sortSubgraph(g, v, cg, biasRight) {
		var movable = g.children(v);
		var node = g.node(v);
		var bl = node ? node.borderLeft : void 0;
		var br = node ? node.borderRight : void 0;
		var subgraphs = {};
		if (bl) movable = _.filter(movable, function(w) {
			return w !== bl && w !== br;
		});
		var barycenters = barycenter(g, movable);
		_.forEach(barycenters, function(entry) {
			if (g.children(entry.v).length) {
				var subgraphResult = sortSubgraph(g, entry.v, cg, biasRight);
				subgraphs[entry.v] = subgraphResult;
				if (_.has(subgraphResult, "barycenter")) mergeBarycenters(entry, subgraphResult);
			}
		});
		var entries = resolveConflicts(barycenters, cg);
		expandSubgraphs(entries, subgraphs);
		var result = sort(entries, biasRight);
		if (bl) {
			result.vs = _.flatten([
				bl,
				result.vs,
				br
			], true);
			if (g.predecessors(bl).length) {
				var blPred = g.node(g.predecessors(bl)[0]), brPred = g.node(g.predecessors(br)[0]);
				if (!_.has(result, "barycenter")) {
					result.barycenter = 0;
					result.weight = 0;
				}
				result.barycenter = (result.barycenter * result.weight + blPred.order + brPred.order) / (result.weight + 2);
				result.weight += 2;
			}
		}
		return result;
	}
	function expandSubgraphs(entries, subgraphs) {
		_.forEach(entries, function(entry) {
			entry.vs = _.flatten(entry.vs.map(function(v) {
				if (subgraphs[v]) return subgraphs[v].vs;
				return v;
			}), true);
		});
	}
	function mergeBarycenters(target, other) {
		if (!_.isUndefined(target.barycenter)) {
			target.barycenter = (target.barycenter * target.weight + other.barycenter * other.weight) / (target.weight + other.weight);
			target.weight += other.weight;
		} else {
			target.barycenter = other.barycenter;
			target.weight = other.weight;
		}
	}
}));
// ../../node_modules/dagre/lib/order/build-layer-graph.js
var require_build_layer_graph = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var Graph = require_graphlib().Graph;
	module.exports = buildLayerGraph;
	function buildLayerGraph(g, rank, relationship) {
		var root = createRootNode(g), result = new Graph({ compound: true }).setGraph({ root }).setDefaultNodeLabel(function(v) {
			return g.node(v);
		});
		_.forEach(g.nodes(), function(v) {
			var node = g.node(v), parent = g.parent(v);
			if (node.rank === rank || node.minRank <= rank && rank <= node.maxRank) {
				result.setNode(v);
				result.setParent(v, parent || root);
				_.forEach(g[relationship](v), function(e) {
					var u = e.v === v ? e.w : e.v, edge = result.edge(u, v), weight = !_.isUndefined(edge) ? edge.weight : 0;
					result.setEdge(u, v, { weight: g.edge(e).weight + weight });
				});
				if (_.has(node, "minRank")) result.setNode(v, {
					borderLeft: node.borderLeft[rank],
					borderRight: node.borderRight[rank]
				});
			}
		});
		return result;
	}
	function createRootNode(g) {
		var v;
		while (g.hasNode(v = _.uniqueId("_root")));
		return v;
	}
}));
// ../../node_modules/dagre/lib/order/add-subgraph-constraints.js
var require_add_subgraph_constraints = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	module.exports = addSubgraphConstraints;
	function addSubgraphConstraints(g, cg, vs) {
		var prev = {}, rootPrev;
		_.forEach(vs, function(v) {
			var child = g.parent(v), parent, prevChild;
			while (child) {
				parent = g.parent(child);
				if (parent) {
					prevChild = prev[parent];
					prev[parent] = child;
				} else {
					prevChild = rootPrev;
					rootPrev = child;
				}
				if (prevChild && prevChild !== child) {
					cg.setEdge(prevChild, child);
					return;
				}
				child = parent;
			}
		});
	}
}));
// ../../node_modules/dagre/lib/order/index.js
var require_order = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var initOrder = require_init_order();
	var crossCount = require_cross_count();
	var sortSubgraph = require_sort_subgraph();
	var buildLayerGraph = require_build_layer_graph();
	var addSubgraphConstraints = require_add_subgraph_constraints();
	var Graph = require_graphlib().Graph;
	var util = require_util$1();
	module.exports = order;
	function order(g) {
		var maxRank = util.maxRank(g), downLayerGraphs = buildLayerGraphs(g, _.range(1, maxRank + 1), "inEdges"), upLayerGraphs = buildLayerGraphs(g, _.range(maxRank - 1, -1, -1), "outEdges");
		var layering = initOrder(g);
		assignOrder(g, layering);
		var bestCC = Number.POSITIVE_INFINITY, best;
		for (var i = 0, lastBest = 0; lastBest < 4; ++i, ++lastBest) {
			sweepLayerGraphs(i % 2 ? downLayerGraphs : upLayerGraphs, i % 4 >= 2);
			layering = util.buildLayerMatrix(g);
			var cc = crossCount(g, layering);
			if (cc < bestCC) {
				lastBest = 0;
				best = _.cloneDeep(layering);
				bestCC = cc;
			}
		}
		assignOrder(g, best);
	}
	function buildLayerGraphs(g, ranks, relationship) {
		return _.map(ranks, function(rank) {
			return buildLayerGraph(g, rank, relationship);
		});
	}
	function sweepLayerGraphs(layerGraphs, biasRight) {
		var cg = new Graph();
		_.forEach(layerGraphs, function(lg) {
			var sorted = sortSubgraph(lg, lg.graph().root, cg, biasRight);
			_.forEach(sorted.vs, function(v, i) {
				lg.node(v).order = i;
			});
			addSubgraphConstraints(lg, cg, sorted.vs);
		});
	}
	function assignOrder(g, layering) {
		_.forEach(layering, function(layer) {
			_.forEach(layer, function(v, i) {
				g.node(v).order = i;
			});
		});
	}
}));
// ../../node_modules/dagre/lib/position/bk.js
var require_bk = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var Graph = require_graphlib().Graph;
	var util = require_util$1();
	module.exports = {
		positionX,
		findType1Conflicts,
		findType2Conflicts,
		addConflict,
		hasConflict,
		verticalAlignment,
		horizontalCompaction,
		alignCoordinates,
		findSmallestWidthAlignment,
		balance
	};
	function findType1Conflicts(g, layering) {
		var conflicts = {};
		function visitLayer(prevLayer, layer) {
			var k0 = 0, scanPos = 0, prevLayerLength = prevLayer.length, lastNode = _.last(layer);
			_.forEach(layer, function(v, i) {
				var w = findOtherInnerSegmentNode(g, v), k1 = w ? g.node(w).order : prevLayerLength;
				if (w || v === lastNode) {
					_.forEach(layer.slice(scanPos, i + 1), function(scanNode) {
						_.forEach(g.predecessors(scanNode), function(u) {
							var uLabel = g.node(u), uPos = uLabel.order;
							if ((uPos < k0 || k1 < uPos) && !(uLabel.dummy && g.node(scanNode).dummy)) addConflict(conflicts, u, scanNode);
						});
					});
					scanPos = i + 1;
					k0 = k1;
				}
			});
			return layer;
		}
		_.reduce(layering, visitLayer);
		return conflicts;
	}
	function findType2Conflicts(g, layering) {
		var conflicts = {};
		function scan(south, southPos, southEnd, prevNorthBorder, nextNorthBorder) {
			var v;
			_.forEach(_.range(southPos, southEnd), function(i) {
				v = south[i];
				if (g.node(v).dummy) _.forEach(g.predecessors(v), function(u) {
					var uNode = g.node(u);
					if (uNode.dummy && (uNode.order < prevNorthBorder || uNode.order > nextNorthBorder)) addConflict(conflicts, u, v);
				});
			});
		}
		function visitLayer(north, south) {
			var prevNorthPos = -1, nextNorthPos, southPos = 0;
			_.forEach(south, function(v, southLookahead) {
				if (g.node(v).dummy === "border") {
					var predecessors = g.predecessors(v);
					if (predecessors.length) {
						nextNorthPos = g.node(predecessors[0]).order;
						scan(south, southPos, southLookahead, prevNorthPos, nextNorthPos);
						southPos = southLookahead;
						prevNorthPos = nextNorthPos;
					}
				}
				scan(south, southPos, south.length, nextNorthPos, north.length);
			});
			return south;
		}
		_.reduce(layering, visitLayer);
		return conflicts;
	}
	function findOtherInnerSegmentNode(g, v) {
		if (g.node(v).dummy) return _.find(g.predecessors(v), function(u) {
			return g.node(u).dummy;
		});
	}
	function addConflict(conflicts, v, w) {
		if (v > w) {
			var tmp = v;
			v = w;
			w = tmp;
		}
		var conflictsV = conflicts[v];
		if (!conflictsV) conflicts[v] = conflictsV = {};
		conflictsV[w] = true;
	}
	function hasConflict(conflicts, v, w) {
		if (v > w) {
			var tmp = v;
			v = w;
			w = tmp;
		}
		return _.has(conflicts[v], w);
	}
	function verticalAlignment(g, layering, conflicts, neighborFn) {
		var root = {}, align = {}, pos = {};
		_.forEach(layering, function(layer) {
			_.forEach(layer, function(v, order) {
				root[v] = v;
				align[v] = v;
				pos[v] = order;
			});
		});
		_.forEach(layering, function(layer) {
			var prevIdx = -1;
			_.forEach(layer, function(v) {
				var ws = neighborFn(v);
				if (ws.length) {
					ws = _.sortBy(ws, function(w) {
						return pos[w];
					});
					var mp = (ws.length - 1) / 2;
					for (var i = Math.floor(mp), il = Math.ceil(mp); i <= il; ++i) {
						var w = ws[i];
						if (align[v] === v && prevIdx < pos[w] && !hasConflict(conflicts, v, w)) {
							align[w] = v;
							align[v] = root[v] = root[w];
							prevIdx = pos[w];
						}
					}
				}
			});
		});
		return {
			root,
			align
		};
	}
	function horizontalCompaction(g, layering, root, align, reverseSep) {
		var xs = {}, blockG = buildBlockGraph(g, layering, root, reverseSep), borderType = reverseSep ? "borderLeft" : "borderRight";
		function iterate(setXsFunc, nextNodesFunc) {
			var stack = blockG.nodes();
			var elem = stack.pop();
			var visited = {};
			while (elem) {
				if (visited[elem]) setXsFunc(elem);
				else {
					visited[elem] = true;
					stack.push(elem);
					stack = stack.concat(nextNodesFunc(elem));
				}
				elem = stack.pop();
			}
		}
		function pass1(elem) {
			xs[elem] = blockG.inEdges(elem).reduce(function(acc, e) {
				return Math.max(acc, xs[e.v] + blockG.edge(e));
			}, 0);
		}
		function pass2(elem) {
			var min = blockG.outEdges(elem).reduce(function(acc, e) {
				return Math.min(acc, xs[e.w] - blockG.edge(e));
			}, Number.POSITIVE_INFINITY);
			var node = g.node(elem);
			if (min !== Number.POSITIVE_INFINITY && node.borderType !== borderType) xs[elem] = Math.max(xs[elem], min);
		}
		iterate(pass1, blockG.predecessors.bind(blockG));
		iterate(pass2, blockG.successors.bind(blockG));
		_.forEach(align, function(v) {
			xs[v] = xs[root[v]];
		});
		return xs;
	}
	function buildBlockGraph(g, layering, root, reverseSep) {
		var blockGraph = new Graph(), graphLabel = g.graph(), sepFn = sep(graphLabel.nodesep, graphLabel.edgesep, reverseSep);
		_.forEach(layering, function(layer) {
			var u;
			_.forEach(layer, function(v) {
				var vRoot = root[v];
				blockGraph.setNode(vRoot);
				if (u) {
					var uRoot = root[u], prevMax = blockGraph.edge(uRoot, vRoot);
					blockGraph.setEdge(uRoot, vRoot, Math.max(sepFn(g, v, u), prevMax || 0));
				}
				u = v;
			});
		});
		return blockGraph;
	}
	function findSmallestWidthAlignment(g, xss) {
		return _.minBy(_.values(xss), function(xs) {
			var max = Number.NEGATIVE_INFINITY;
			var min = Number.POSITIVE_INFINITY;
			_.forIn(xs, function(x, v) {
				var halfWidth = width(g, v) / 2;
				max = Math.max(x + halfWidth, max);
				min = Math.min(x - halfWidth, min);
			});
			return max - min;
		});
	}
	function alignCoordinates(xss, alignTo) {
		var alignToVals = _.values(alignTo), alignToMin = _.min(alignToVals), alignToMax = _.max(alignToVals);
		_.forEach(["u", "d"], function(vert) {
			_.forEach(["l", "r"], function(horiz) {
				var alignment = vert + horiz, xs = xss[alignment], delta;
				if (xs === alignTo) return;
				var xsVals = _.values(xs);
				delta = horiz === "l" ? alignToMin - _.min(xsVals) : alignToMax - _.max(xsVals);
				if (delta) xss[alignment] = _.mapValues(xs, function(x) {
					return x + delta;
				});
			});
		});
	}
	function balance(xss, align) {
		return _.mapValues(xss.ul, function(ignore, v) {
			if (align) return xss[align.toLowerCase()][v];
			else {
				var xs = _.sortBy(_.map(xss, v));
				return (xs[1] + xs[2]) / 2;
			}
		});
	}
	function positionX(g) {
		var layering = util.buildLayerMatrix(g);
		var conflicts = _.merge(findType1Conflicts(g, layering), findType2Conflicts(g, layering));
		var xss = {};
		var adjustedLayering;
		_.forEach(["u", "d"], function(vert) {
			adjustedLayering = vert === "u" ? layering : _.values(layering).reverse();
			_.forEach(["l", "r"], function(horiz) {
				if (horiz === "r") adjustedLayering = _.map(adjustedLayering, function(inner) {
					return _.values(inner).reverse();
				});
				var neighborFn = (vert === "u" ? g.predecessors : g.successors).bind(g);
				var align = verticalAlignment(g, adjustedLayering, conflicts, neighborFn);
				var xs = horizontalCompaction(g, adjustedLayering, align.root, align.align, horiz === "r");
				if (horiz === "r") xs = _.mapValues(xs, function(x) {
					return -x;
				});
				xss[vert + horiz] = xs;
			});
		});
		alignCoordinates(xss, findSmallestWidthAlignment(g, xss));
		return balance(xss, g.graph().align);
	}
	function sep(nodeSep, edgeSep, reverseSep) {
		return function(g, v, w) {
			var vLabel = g.node(v);
			var wLabel = g.node(w);
			var sum = 0;
			var delta;
			sum += vLabel.width / 2;
			if (_.has(vLabel, "labelpos")) switch (vLabel.labelpos.toLowerCase()) {
				case "l":
					delta = -vLabel.width / 2;
					break;
				case "r": delta = vLabel.width / 2;
			}
			if (delta) sum += reverseSep ? delta : -delta;
			delta = 0;
			sum += (vLabel.dummy ? edgeSep : nodeSep) / 2;
			sum += (wLabel.dummy ? edgeSep : nodeSep) / 2;
			sum += wLabel.width / 2;
			if (_.has(wLabel, "labelpos")) switch (wLabel.labelpos.toLowerCase()) {
				case "l":
					delta = wLabel.width / 2;
					break;
				case "r": delta = -wLabel.width / 2;
			}
			if (delta) sum += reverseSep ? delta : -delta;
			delta = 0;
			return sum;
		};
	}
	function width(g, v) {
		return g.node(v).width;
	}
}));
// ../../node_modules/dagre/lib/position/index.js
var require_position = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var util = require_util$1();
	var positionX = require_bk().positionX;
	module.exports = position;
	function position(g) {
		g = util.asNonCompoundGraph(g);
		positionY(g);
		_.forEach(positionX(g), function(x, v) {
			g.node(v).x = x;
		});
	}
	function positionY(g) {
		var layering = util.buildLayerMatrix(g);
		var rankSep = g.graph().ranksep;
		var prevY = 0;
		_.forEach(layering, function(layer) {
			var maxHeight = _.max(_.map(layer, function(v) {
				return g.node(v).height;
			}));
			_.forEach(layer, function(v) {
				g.node(v).y = prevY + maxHeight / 2;
			});
			prevY += maxHeight + rankSep;
		});
	}
}));
// ../../node_modules/dagre/lib/layout.js
var require_layout = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var acyclic = require_acyclic();
	var normalize = require_normalize();
	var rank = require_rank();
	var normalizeRanks = require_util$1().normalizeRanks;
	var parentDummyChains = require_parent_dummy_chains();
	var removeEmptyRanks = require_util$1().removeEmptyRanks;
	var nestingGraph = require_nesting_graph();
	var addBorderSegments = require_add_border_segments();
	var coordinateSystem = require_coordinate_system();
	var order = require_order();
	var position = require_position();
	var util = require_util$1();
	var Graph = require_graphlib().Graph;
	module.exports = layout;
	function layout(g, opts) {
		var time = opts && opts.debugTiming ? util.time : util.notime;
		time("layout", function() {
			var layoutGraph = time("  buildLayoutGraph", function() {
				return buildLayoutGraph(g);
			});
			time("  runLayout", function() {
				runLayout(layoutGraph, time);
			});
			time("  updateInputGraph", function() {
				updateInputGraph(g, layoutGraph);
			});
		});
	}
	function runLayout(g, time) {
		time("    makeSpaceForEdgeLabels", function() {
			makeSpaceForEdgeLabels(g);
		});
		time("    removeSelfEdges", function() {
			removeSelfEdges(g);
		});
		time("    acyclic", function() {
			acyclic.run(g);
		});
		time("    nestingGraph.run", function() {
			nestingGraph.run(g);
		});
		time("    rank", function() {
			rank(util.asNonCompoundGraph(g));
		});
		time("    injectEdgeLabelProxies", function() {
			injectEdgeLabelProxies(g);
		});
		time("    removeEmptyRanks", function() {
			removeEmptyRanks(g);
		});
		time("    nestingGraph.cleanup", function() {
			nestingGraph.cleanup(g);
		});
		time("    normalizeRanks", function() {
			normalizeRanks(g);
		});
		time("    assignRankMinMax", function() {
			assignRankMinMax(g);
		});
		time("    removeEdgeLabelProxies", function() {
			removeEdgeLabelProxies(g);
		});
		time("    normalize.run", function() {
			normalize.run(g);
		});
		time("    parentDummyChains", function() {
			parentDummyChains(g);
		});
		time("    addBorderSegments", function() {
			addBorderSegments(g);
		});
		time("    order", function() {
			order(g);
		});
		time("    insertSelfEdges", function() {
			insertSelfEdges(g);
		});
		time("    adjustCoordinateSystem", function() {
			coordinateSystem.adjust(g);
		});
		time("    position", function() {
			position(g);
		});
		time("    positionSelfEdges", function() {
			positionSelfEdges(g);
		});
		time("    removeBorderNodes", function() {
			removeBorderNodes(g);
		});
		time("    normalize.undo", function() {
			normalize.undo(g);
		});
		time("    fixupEdgeLabelCoords", function() {
			fixupEdgeLabelCoords(g);
		});
		time("    undoCoordinateSystem", function() {
			coordinateSystem.undo(g);
		});
		time("    translateGraph", function() {
			translateGraph(g);
		});
		time("    assignNodeIntersects", function() {
			assignNodeIntersects(g);
		});
		time("    reversePoints", function() {
			reversePointsForReversedEdges(g);
		});
		time("    acyclic.undo", function() {
			acyclic.undo(g);
		});
	}
	function updateInputGraph(inputGraph, layoutGraph) {
		_.forEach(inputGraph.nodes(), function(v) {
			var inputLabel = inputGraph.node(v);
			var layoutLabel = layoutGraph.node(v);
			if (inputLabel) {
				inputLabel.x = layoutLabel.x;
				inputLabel.y = layoutLabel.y;
				if (layoutGraph.children(v).length) {
					inputLabel.width = layoutLabel.width;
					inputLabel.height = layoutLabel.height;
				}
			}
		});
		_.forEach(inputGraph.edges(), function(e) {
			var inputLabel = inputGraph.edge(e);
			var layoutLabel = layoutGraph.edge(e);
			inputLabel.points = layoutLabel.points;
			if (_.has(layoutLabel, "x")) {
				inputLabel.x = layoutLabel.x;
				inputLabel.y = layoutLabel.y;
			}
		});
		inputGraph.graph().width = layoutGraph.graph().width;
		inputGraph.graph().height = layoutGraph.graph().height;
	}
	var graphNumAttrs = [
		"nodesep",
		"edgesep",
		"ranksep",
		"marginx",
		"marginy"
	];
	var graphDefaults = {
		ranksep: 50,
		edgesep: 20,
		nodesep: 50,
		rankdir: "tb"
	};
	var graphAttrs = [
		"acyclicer",
		"ranker",
		"rankdir",
		"align"
	];
	var nodeNumAttrs = ["width", "height"];
	var nodeDefaults = {
		width: 0,
		height: 0
	};
	var edgeNumAttrs = [
		"minlen",
		"weight",
		"width",
		"height",
		"labeloffset"
	];
	var edgeDefaults = {
		minlen: 1,
		weight: 1,
		width: 0,
		height: 0,
		labeloffset: 10,
		labelpos: "r"
	};
	var edgeAttrs = ["labelpos"];
	function buildLayoutGraph(inputGraph) {
		var g = new Graph({
			multigraph: true,
			compound: true
		});
		var graph = canonicalize(inputGraph.graph());
		g.setGraph(_.merge({}, graphDefaults, selectNumberAttrs(graph, graphNumAttrs), _.pick(graph, graphAttrs)));
		_.forEach(inputGraph.nodes(), function(v) {
			var node = canonicalize(inputGraph.node(v));
			g.setNode(v, _.defaults(selectNumberAttrs(node, nodeNumAttrs), nodeDefaults));
			g.setParent(v, inputGraph.parent(v));
		});
		_.forEach(inputGraph.edges(), function(e) {
			var edge = canonicalize(inputGraph.edge(e));
			g.setEdge(e, _.merge({}, edgeDefaults, selectNumberAttrs(edge, edgeNumAttrs), _.pick(edge, edgeAttrs)));
		});
		return g;
	}
	function makeSpaceForEdgeLabels(g) {
		var graph = g.graph();
		graph.ranksep /= 2;
		_.forEach(g.edges(), function(e) {
			var edge = g.edge(e);
			edge.minlen *= 2;
			if (edge.labelpos.toLowerCase() !== "c") {
				if (graph.rankdir === "TB" || graph.rankdir === "BT") edge.width += edge.labeloffset;
				else edge.height += edge.labeloffset;
			}
		});
	}
	function injectEdgeLabelProxies(g) {
		_.forEach(g.edges(), function(e) {
			var edge = g.edge(e);
			if (edge.width && edge.height) {
				var v = g.node(e.v);
				var label = {
					rank: (g.node(e.w).rank - v.rank) / 2 + v.rank,
					e
				};
				util.addDummyNode(g, "edge-proxy", label, "_ep");
			}
		});
	}
	function assignRankMinMax(g) {
		var maxRank = 0;
		_.forEach(g.nodes(), function(v) {
			var node = g.node(v);
			if (node.borderTop) {
				node.minRank = g.node(node.borderTop).rank;
				node.maxRank = g.node(node.borderBottom).rank;
				maxRank = _.max(maxRank, node.maxRank);
			}
		});
		g.graph().maxRank = maxRank;
	}
	function removeEdgeLabelProxies(g) {
		_.forEach(g.nodes(), function(v) {
			var node = g.node(v);
			if (node.dummy === "edge-proxy") {
				g.edge(node.e).labelRank = node.rank;
				g.removeNode(v);
			}
		});
	}
	function translateGraph(g) {
		var minX = Number.POSITIVE_INFINITY;
		var maxX = 0;
		var minY = Number.POSITIVE_INFINITY;
		var maxY = 0;
		var graphLabel = g.graph();
		var marginX = graphLabel.marginx || 0;
		var marginY = graphLabel.marginy || 0;
		function getExtremes(attrs) {
			var x = attrs.x;
			var y = attrs.y;
			var w = attrs.width;
			var h = attrs.height;
			minX = Math.min(minX, x - w / 2);
			maxX = Math.max(maxX, x + w / 2);
			minY = Math.min(minY, y - h / 2);
			maxY = Math.max(maxY, y + h / 2);
		}
		_.forEach(g.nodes(), function(v) {
			getExtremes(g.node(v));
		});
		_.forEach(g.edges(), function(e) {
			var edge = g.edge(e);
			if (_.has(edge, "x")) getExtremes(edge);
		});
		minX -= marginX;
		minY -= marginY;
		_.forEach(g.nodes(), function(v) {
			var node = g.node(v);
			node.x -= minX;
			node.y -= minY;
		});
		_.forEach(g.edges(), function(e) {
			var edge = g.edge(e);
			_.forEach(edge.points, function(p) {
				p.x -= minX;
				p.y -= minY;
			});
			if (_.has(edge, "x")) edge.x -= minX;
			if (_.has(edge, "y")) edge.y -= minY;
		});
		graphLabel.width = maxX - minX + marginX;
		graphLabel.height = maxY - minY + marginY;
	}
	function assignNodeIntersects(g) {
		_.forEach(g.edges(), function(e) {
			var edge = g.edge(e);
			var nodeV = g.node(e.v);
			var nodeW = g.node(e.w);
			var p1, p2;
			if (!edge.points) {
				edge.points = [];
				p1 = nodeW;
				p2 = nodeV;
			} else {
				p1 = edge.points[0];
				p2 = edge.points[edge.points.length - 1];
			}
			edge.points.unshift(util.intersectRect(nodeV, p1));
			edge.points.push(util.intersectRect(nodeW, p2));
		});
	}
	function fixupEdgeLabelCoords(g) {
		_.forEach(g.edges(), function(e) {
			var edge = g.edge(e);
			if (_.has(edge, "x")) {
				if (edge.labelpos === "l" || edge.labelpos === "r") edge.width -= edge.labeloffset;
				switch (edge.labelpos) {
					case "l":
						edge.x -= edge.width / 2 + edge.labeloffset;
						break;
					case "r": edge.x += edge.width / 2 + edge.labeloffset;
				}
			}
		});
	}
	function reversePointsForReversedEdges(g) {
		_.forEach(g.edges(), function(e) {
			var edge = g.edge(e);
			if (edge.reversed) edge.points.reverse();
		});
	}
	function removeBorderNodes(g) {
		_.forEach(g.nodes(), function(v) {
			if (g.children(v).length) {
				var node = g.node(v);
				var t = g.node(node.borderTop);
				var b = g.node(node.borderBottom);
				var l = g.node(_.last(node.borderLeft));
				var r = g.node(_.last(node.borderRight));
				node.width = Math.abs(r.x - l.x);
				node.height = Math.abs(b.y - t.y);
				node.x = l.x + node.width / 2;
				node.y = t.y + node.height / 2;
			}
		});
		_.forEach(g.nodes(), function(v) {
			if (g.node(v).dummy === "border") g.removeNode(v);
		});
	}
	function removeSelfEdges(g) {
		_.forEach(g.edges(), function(e) {
			if (e.v === e.w) {
				var node = g.node(e.v);
				if (!node.selfEdges) node.selfEdges = [];
				node.selfEdges.push({
					e,
					label: g.edge(e)
				});
				g.removeEdge(e);
			}
		});
	}
	function insertSelfEdges(g) {
		var layers = util.buildLayerMatrix(g);
		_.forEach(layers, function(layer) {
			var orderShift = 0;
			_.forEach(layer, function(v, i) {
				var node = g.node(v);
				node.order = i + orderShift;
				_.forEach(node.selfEdges, function(selfEdge) {
					util.addDummyNode(g, "selfedge", {
						width: selfEdge.label.width,
						height: selfEdge.label.height,
						rank: node.rank,
						order: i + ++orderShift,
						e: selfEdge.e,
						label: selfEdge.label
					}, "_se");
				});
				delete node.selfEdges;
			});
		});
	}
	function positionSelfEdges(g) {
		_.forEach(g.nodes(), function(v) {
			var node = g.node(v);
			if (node.dummy === "selfedge") {
				var selfNode = g.node(node.e.v);
				var x = selfNode.x + selfNode.width / 2;
				var y = selfNode.y;
				var dx = node.x - x;
				var dy = selfNode.height / 2;
				g.setEdge(node.e, node.label);
				g.removeNode(v);
				node.label.points = [
					{
						x: x + 2 * dx / 3,
						y: y - dy
					},
					{
						x: x + 5 * dx / 6,
						y: y - dy
					},
					{
						x: x + dx,
						y
					},
					{
						x: x + 5 * dx / 6,
						y: y + dy
					},
					{
						x: x + 2 * dx / 3,
						y: y + dy
					}
				];
				node.label.x = node.x;
				node.label.y = node.y;
			}
		});
	}
	function selectNumberAttrs(obj, attrs) {
		return _.mapValues(_.pick(obj, attrs), Number);
	}
	function canonicalize(attrs) {
		var newAttrs = {};
		_.forEach(attrs, function(v, k) {
			newAttrs[k.toLowerCase()] = v;
		});
		return newAttrs;
	}
}));
// ../../node_modules/dagre/lib/debug.js
var require_debug = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	var _ = require_lodash();
	var util = require_util$1();
	var Graph = require_graphlib().Graph;
	module.exports = { debugOrdering };
	/* istanbul ignore next */
	function debugOrdering(g) {
		var layerMatrix = util.buildLayerMatrix(g);
		var h = new Graph({
			compound: true,
			multigraph: true
		}).setGraph({});
		_.forEach(g.nodes(), function(v) {
			h.setNode(v, { label: v });
			h.setParent(v, "layer" + g.node(v).rank);
		});
		_.forEach(g.edges(), function(e) {
			h.setEdge(e.v, e.w, {}, e.name);
		});
		_.forEach(layerMatrix, function(layer, i) {
			var layerV = "layer" + i;
			h.setNode(layerV, { rank: "same" });
			_.reduce(layer, function(u, v) {
				h.setEdge(u, v, { style: "invis" });
				return v;
			});
		});
		return h;
	}
}));
// ../../node_modules/dagre/lib/version.js
var require_version = /* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = "0.8.5";
}));
// src/orthogonal.ts
var import_dagre = /* @__PURE__ */ __toESM((/* @__PURE__ */ __commonJSMin(((exports, module) => {
	module.exports = {
		graphlib: require_graphlib(),
		layout: require_layout(),
		debug: require_debug(),
		util: {
			time: require_util$1().time,
			notime: require_util$1().notime
		},
		version: require_version()
	};
})))(), 1);
var centre$1 = (r) => ({
	x: r.x + r.width / 2,
	y: r.y + r.height / 2
});
var within$1 = (value, from, to) => value >= from && value <= to;
/** Midpoint of the gap between two non-overlapping spans. */
function gapMid(aFrom, aTo, bFrom, bTo) {
	return aTo <= bFrom ? (aTo + bFrom) / 2 : (bTo + aFrom) / 2;
}
/**
* The points from `r`'s border to (not including) `c`, every segment
* axis-aligned. Beside the node, the route leaves the facing side at
* `c`'s height; above or below, at `c`'s x; diagonally away, it leaves
* from the side's centre and turns once.
*/
function connect(r, c) {
	const right = r.x + r.width;
	const bottom = r.y + r.height;
	const besideX = !within$1(c.x, r.x, right);
	const besideY = !within$1(c.y, r.y, bottom);
	if (besideX && !besideY) return [{
		x: c.x < r.x ? r.x : right,
		y: c.y
	}];
	if (besideY && !besideX) return [{
		x: c.x,
		y: c.y < r.y ? r.y : bottom
	}];
	if (!besideX && !besideY) return [centre$1(r)];
	const mid = centre$1(r);
	return [{
		x: c.x < r.x ? r.x : right,
		y: mid.y
	}, {
		x: c.x,
		y: mid.y
	}];
}
/**
* The route an unarranged relationship takes: a straight run where the
* nodes face each other, otherwise a Z through the middle of the gap,
* horizontal first when the nodes are further apart across than down.
* `offset` fans out relationships that share a node pair, the job
* `curveOffset` does for curves.
*/
function autoCorners(s, t, offset) {
	const sc = centre$1(s);
	const tc = centre$1(t);
	const overlapX = Math.max(s.x, t.x) < Math.min(s.x + s.width, t.x + t.width);
	const overlapY = Math.max(s.y, t.y) < Math.min(s.y + s.height, t.y + t.height);
	if (overlapX && overlapY) return [];
	if (overlapY) {
		const y = (Math.max(s.y, t.y) + Math.min(s.y + s.height, t.y + t.height)) / 2;
		return [{
			x: gapMid(s.x, s.x + s.width, t.x, t.x + t.width),
			y: y + offset
		}];
	}
	if (overlapX) return [{
		x: (Math.max(s.x, t.x) + Math.min(s.x + s.width, t.x + t.width)) / 2 + offset,
		y: gapMid(s.y, s.y + s.height, t.y, t.y + t.height)
	}];
	if (Math.abs(tc.x - sc.x) >= Math.abs(tc.y - sc.y)) {
		const x = gapMid(s.x, s.x + s.width, t.x, t.x + t.width) + offset;
		return [{
			x,
			y: sc.y
		}, {
			x,
			y: tc.y
		}];
	}
	const y = gapMid(s.y, s.y + s.height, t.y, t.y + t.height) + offset;
	return [{
		x: sc.x,
		y
	}, {
		x: tc.x,
		y
	}];
}
var vertical = (side) => side === "top" || side === "bottom";
/** Whether `p` lies further out from the node than `from`, past `side`. */
function ahead(side, from, p) {
	switch (side) {
		case "top": return p.y < from.y;
		case "bottom": return p.y > from.y;
		case "left": return p.x < from.x;
		case "right": return p.x > from.x;
	}
}
/**
* Where a route pinned to `side` of `r` meets it, and the end of its stub.
* Along the side the attachment follows the route — it sits level with
* `toward`, the next point the route visits — clamped clear of the
* corners, so pinning a side never fixes the point on it.
*/
function pin(r, side, toward) {
	const clamp = (v, from, length) => {
		const margin = Math.min(12, length / 4);
		return Math.min(Math.max(v, from + margin), from + length - margin);
	};
	switch (side) {
		case "top": {
			const x = clamp(toward.x, r.x, r.width);
			return [{
				x,
				y: r.y
			}, {
				x,
				y: r.y - 20
			}];
		}
		case "bottom": {
			const x = clamp(toward.x, r.x, r.width);
			return [{
				x,
				y: r.y + r.height
			}, {
				x,
				y: r.y + r.height + 20
			}];
		}
		case "left": {
			const y = clamp(toward.y, r.y, r.height);
			return [{
				x: r.x,
				y
			}, {
				x: r.x - 20,
				y
			}];
		}
		case "right": {
			const y = clamp(toward.y, r.y, r.height);
			return [{
				x: r.x + r.width,
				y
			}, {
				x: r.x + r.width + 20,
				y
			}];
		}
	}
}
/**
* The points between a pinned side's stub and `next`, every segment
* axis-aligned. Ahead of the side, the route carries straight on and
* turns once. Behind it, it goes round the node rather than through it:
* sideways past the nearer corner, then on. Only a detour the node is
* actually in the way of is taken.
*/
function leave(r, side, stub, next) {
	if (ahead(side, stub, next)) {
		if (vertical(side) ? stub.x === next.x : stub.y === next.y) return [];
		return vertical(side) ? [{
			x: stub.x,
			y: next.y
		}] : [{
			x: next.x,
			y: stub.y
		}];
	}
	if (vertical(side)) {
		const left = r.x - 20;
		const right = r.x + r.width + 20;
		if (next.x <= left || next.x >= right) return [{
			x: next.x,
			y: stub.y
		}];
		const x = next.x < r.x + r.width / 2 ? left : right;
		return [{
			x,
			y: stub.y
		}, {
			x,
			y: next.y
		}];
	}
	const top = r.y - 20;
	const bottom = r.y + r.height + 20;
	if (next.y <= top || next.y >= bottom) return [{
		x: stub.x,
		y: next.y
	}];
	const y = next.y < r.y + r.height / 2 ? top : bottom;
	return [{
		x: stub.x,
		y
	}, {
		x: next.x,
		y
	}];
}
function dedupe(points) {
	return points.filter((p, i) => i === 0 || p.x !== points[i - 1].x || p.y !== points[i - 1].y);
}
/**
* The full route from `source`'s border to `target`'s, through `bends`
* (or an automatic route when there are none). Bends that do not share
* an axis — free bend points placed in a curved style — get an elbow
* between them, horizontal first, so the result is always orthogonal.
*/
function orthogonalRoute(source, target, bends = [], offset = 0, pins = {}) {
	const pinned = Boolean(pins.source || pins.target);
	const corners = bends.length > 0 ? bends.map(([x, y]) => ({
		x,
		y
	})) : pinned ? [] : autoCorners(source, target, offset);
	if (pinned) return pinnedRoute(source, target, corners, pins);
	if (corners.length === 0) return [centre$1(source), centre$1(target)];
	const interior = [corners[0]];
	for (const c of corners.slice(1)) {
		const prev = interior[interior.length - 1];
		if (prev.x !== c.x && prev.y !== c.y) interior.push({
			x: c.x,
			y: prev.y
		});
		interior.push(c);
	}
	const head = connect(source, interior[0]);
	const tail = connect(target, interior[interior.length - 1]).reverse();
	return dedupe([
		...head,
		...interior,
		...tail
	]);
}
/**
* A route with one or both ends pinned to a side (PP-201): out of each
* pinned side along its stub, through the corners, into the other end.
* An unpinned end attaches as it always has, so pinning one end leaves
* the other free.
*/
function pinnedRoute(source, target, corners, pins) {
	const chain = [];
	const push = (p) => {
		const prev = chain[chain.length - 1];
		if (prev && prev.x !== p.x && prev.y !== p.y) chain.push({
			x: p.x,
			y: prev.y
		});
		chain.push(p);
	};
	const last = corners[corners.length - 1];
	const sourcePin = pins.source ? pin(source, pins.source, corners[0] ?? centre$1(target)) : null;
	const targetPin = pins.target ? pin(target, pins.target, last ?? centre$1(source)) : null;
	if (sourcePin && pins.source) {
		const toward = corners[0] ?? targetPin?.[1] ?? centre$1(target);
		chain.push(sourcePin[1], ...leave(source, pins.source, sourcePin[1], toward));
	}
	corners.forEach(push);
	if (targetPin && pins.target) {
		const from = chain[chain.length - 1] ?? centre$1(source);
		leave(target, pins.target, targetPin[1], from).reverse().forEach(push);
		push(targetPin[1]);
	}
	const head = sourcePin ? [sourcePin[0]] : connect(source, chain[0]);
	const tail = targetPin ? [targetPin[0]] : connect(target, chain[chain.length - 1]).reverse();
	return dedupe([
		...head,
		...chain,
		...tail
	]);
}
/** Group the route's segments into collinear runs, one handle each. */
function segmentRuns(points) {
	const runs = [];
	for (let i = 0; i < points.length - 1; i++) {
		const a = points[i];
		const b = points[i + 1];
		const axis = a.y === b.y ? "h" : a.x === b.x ? "v" : null;
		if (axis === null) continue;
		const last = runs[runs.length - 1];
		if (last && last.axis === axis && last.end === i) last.end = i + 1;
		else runs.push({
			start: i,
			end: i + 1,
			axis
		});
	}
	return runs;
}
/**
* SVG path data for a route; `radius` > 0 rounds each corner (the
* Smooth step look), clamped so a short segment is never overshot.
*/
function orthogonalPath(points, radius = 0) {
	if (points.length === 0) return "";
	const parts = [`M ${points[0].x},${points[0].y}`];
	for (let i = 1; i < points.length - 1; i++) {
		const prev = points[i - 1];
		const cur = points[i];
		const next = points[i + 1];
		const into = Math.hypot(cur.x - prev.x, cur.y - prev.y);
		const out = Math.hypot(next.x - cur.x, next.y - cur.y);
		const r = Math.min(radius, into / 2, out / 2);
		const straight = prev.x === cur.x && cur.x === next.x || prev.y === cur.y && cur.y === next.y;
		if (r <= 0 || straight) {
			parts.push(`L ${cur.x},${cur.y}`);
			continue;
		}
		const a = {
			x: cur.x - (cur.x - prev.x) / into * r,
			y: cur.y - (cur.y - prev.y) / into * r
		};
		const b = {
			x: cur.x + (next.x - cur.x) / out * r,
			y: cur.y + (next.y - cur.y) / out * r
		};
		parts.push(`L ${a.x},${a.y} Q ${cur.x},${cur.y} ${b.x},${b.y}`);
	}
	const end = points[points.length - 1];
	parts.push(`L ${end.x},${end.y}`);
	return parts.join(" ");
}
/** Index (into `segmentRuns`) of the longest run: where the label goes. */
function labelRunIndex(points) {
	let best = -1;
	let bestLength = -1;
	segmentRuns(points).forEach((run, index) => {
		const a = points[run.start];
		const b = points[run.end];
		const length = Math.hypot(b.x - a.x, b.y - a.y);
		if (length > bestLength) {
			bestLength = length;
			best = index;
		}
	});
	return best;
}
/** Where a label sits: the middle of the route's longest run. */
function routeLabelPoint(points) {
	const run = segmentRuns(points)[labelRunIndex(points)];
	if (!run) return points[0] ?? {
		x: 0,
		y: 0
	};
	const a = points[run.start];
	const b = points[run.end];
	return {
		x: (a.x + b.x) / 2,
		y: (a.y + b.y) / 2
	};
}
// src/edgePath.ts
var LINE_STYLES = [
	"bezier",
	"straight",
	"step",
	"smoothstep"
];
/** A stored value as a line style: `"default"` is what browsers kept
before the style had a name of its own, and meant Bezier. */
function asLineStyle(raw) {
	if (raw === "default") return "bezier";
	return LINE_STYLES.find((style) => style === raw);
}
/** Corner radius of a Smooth step route; Step's corners are square. */
var SMOOTH_STEP_RADIUS = 8;
/** Gap between parallel lines joining the same two elements. */
var CURVE_GAP = 48;
/**
* The perpendicular offset for each edge that shares its two elements with
* another, keyed by edge id. Sign-normalised to the canonical pair order,
* so opposite directions bow to opposite sides; the middle edge of an
* odd-sized group keeps the centre line. An edge alone between its pair
* has no entry.
*/
function curveOffsets(edges) {
	const pairKey = (e) => [e.source, e.target].sort().join("|");
	const counts = /* @__PURE__ */ new Map();
	for (const e of edges) counts.set(pairKey(e), (counts.get(pairKey(e)) ?? 0) + 1);
	const seen = /* @__PURE__ */ new Map();
	const offsets = /* @__PURE__ */ new Map();
	for (const e of edges) {
		const key = pairKey(e);
		const total = counts.get(key) ?? 1;
		if (total < 2) continue;
		const index = seen.get(key) ?? 0;
		seen.set(key, index + 1);
		const canonical = e.source <= e.target ? 1 : -1;
		offsets.set(e.id, (index - (total - 1) / 2) * CURVE_GAP * canonical);
	}
	return offsets;
}
var centre = (r) => ({
	x: r.x + r.width / 2,
	y: r.y + r.height / 2
});
/**
* Where the line from `r`'s centre towards `aimAt` crosses its border:
* edges aim at centres (or a curve's control point) while arrowheads still
* start and stop at the box.
*/
function borderIntersection(r, aimAt) {
	const w = r.width / 2;
	const h = r.height / 2;
	const c = centre(r);
	const dx = (aimAt.x - c.x) / (2 * w) || 0;
	const dy = (aimAt.y - c.y) / (2 * h) || 0;
	const scale = 1 / Math.max(Math.abs(dx), Math.abs(dy)) || 1;
	return {
		x: c.x + dx * scale * w,
		y: c.y + dy * scale * h
	};
}
function sideOf(r, p) {
	if (p.x <= r.x + 1) return "left";
	if (p.x >= r.x + r.width - 1) return "right";
	if (p.y <= r.y + 1) return "top";
	return "bottom";
}
/** From a point on `rect`'s border straight in to the outline of a shape
that does not fill its box; the point itself for one that does. */
function reach(rect, p) {
	const side = sideOf(rect, p);
	if (rect.below && side === "bottom") return {
		x: p.x,
		y: p.y + rect.below.height
	};
	if (!rect.gap) return p;
	const upright = side === "left" || side === "right";
	const depth = rect.gap(side, upright ? p.y - rect.y : p.x - rect.x, rect);
	if (!depth) return p;
	const into = side === "left" || side === "top" ? depth : -depth;
	return upright ? {
		x: p.x + into,
		y: p.y
	} : {
		x: p.x,
		y: p.y + into
	};
}
/** Whether `p` is inside `rect`'s outline. */
function within(rect, p) {
	const gap = rect.gap;
	const [x, y] = [p.x - rect.x, p.y - rect.y];
	return x >= gap("left", y, rect) && rect.width - x >= gap("right", y, rect) && y >= gap("top", x, rect) && rect.height - y >= gap("bottom", x, rect);
}
/** Out from `p`, on the bottom of `r`, along the line from its centre to
where that leaves the text under it. */
function pastText(r, text, p) {
	const c = centre(r);
	const [dx, dy] = [p.x - c.x, p.y - c.y];
	const down = text.height / dy;
	const across = dx ? (text.width / 2 - Math.abs(dx)) / Math.abs(dx) : 1e400;
	const t = Math.max(0, Math.min(down, across));
	return {
		x: Math.round((p.x + dx * t) * 100) / 100,
		y: Math.round((p.y + dy * t) * 100) / 100
	};
}
/** `borderIntersection`, carried on along the same line to the outline. */
function outlineIntersection(r, aimAt) {
	const p = borderIntersection(r, aimAt);
	if (r.below && sideOf(r, p) === "bottom") return pastText(r, r.below, p);
	if (!r.gap || within(r, p)) return p;
	const c = centre(r);
	let [outside, inside] = [0, 1];
	for (let i = 0; i < 12; i += 1) {
		const t = (outside + inside) / 2;
		if (within(r, {
			x: p.x + (c.x - p.x) * t,
			y: p.y + (c.y - p.y) * t
		})) inside = t;
		else outside = t;
	}
	return {
		x: Math.round((p.x + (c.x - p.x) * inside) * 100) / 100,
		y: Math.round((p.y + (c.y - p.y) * inside) * 100) / 100
	};
}
function controlOffset(distance, curvature) {
	return distance >= 0 ? .5 * distance : curvature * 25 * Math.sqrt(-distance);
}
function control(side, from, to, curvature) {
	switch (side) {
		case "left": return {
			x: from.x - controlOffset(from.x - to.x, curvature),
			y: from.y
		};
		case "right": return {
			x: from.x + controlOffset(to.x - from.x, curvature),
			y: from.y
		};
		case "top": return {
			x: from.x,
			y: from.y - controlOffset(from.y - to.y, curvature)
		};
		case "bottom": return {
			x: from.x,
			y: from.y + controlOffset(to.y - from.y, curvature)
		};
	}
}
function bezier(s, sSide, t, tSide) {
	const sc = control(sSide, s, t, .25);
	const tc = control(tSide, t, s, .25);
	return {
		path: `M${s.x},${s.y} C${sc.x},${sc.y} ${tc.x},${tc.y} ${t.x},${t.y}`,
		labelX: s.x * .125 + sc.x * .375 + tc.x * .375 + t.x * .125,
		labelY: s.y * .125 + sc.y * .375 + tc.y * .375 + t.y * .125,
		orthogonal: false,
		route: []
	};
}
function asEdgeRouting(value) {
	return value === "orthogonal" || value === "elk" ? value : void 0;
}
/**
* The line between two boxes, as the chosen style draws it.
*
* A Step or Smooth step style, a re-routed edge, an ELK route and a
* `routing Orthogonal` style all draw an orthogonal route. Otherwise saved bend points give
* straight runs through them, a parallel line bows through an offset
* control point, and the rest is a Bezier or a straight line.
*/
function edgeGeometry(input) {
	const { source, target } = input;
	const lineStyle = input.lineStyle ?? "bezier";
	const bends = input.waypoints ?? [];
	const curveOffset = input.curveOffset ?? 0;
	if (asEdgeRouting(input.routing) !== void 0 || input.styleRouting === "orthogonal" || lineStyle === "step" || lineStyle === "smoothstep") {
		const route = orthogonalRoute(source, target, bends, curveOffset, input.sides ?? {});
		const at = routeLabelPoint(route);
		const drawn = [...route];
		drawn[0] = reach(source, route[0]);
		drawn[drawn.length - 1] = reach(target, route[route.length - 1]);
		return {
			path: orthogonalPath(drawn, lineStyle === "smoothstep" ? SMOOTH_STEP_RADIUS : 0),
			labelX: at.x,
			labelY: at.y,
			orthogonal: true,
			route
		};
	}
	if (bends.length > 0) {
		const first = {
			x: bends[0][0],
			y: bends[0][1]
		};
		const last = {
			x: bends[bends.length - 1][0],
			y: bends[bends.length - 1][1]
		};
		const points = [
			outlineIntersection(source, first),
			...bends.map(([x, y]) => ({
				x,
				y
			})),
			outlineIntersection(target, last)
		];
		let longest = 0;
		let longestLength = -1;
		for (let i = 0; i < points.length - 1; i += 1) {
			const length = Math.hypot(points[i + 1].x - points[i].x, points[i + 1].y - points[i].y);
			if (length > longestLength) {
				longestLength = length;
				longest = i;
			}
		}
		return {
			path: points.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x},${p.y}`).join(" "),
			labelX: (points[longest].x + points[longest + 1].x) / 2,
			labelY: (points[longest].y + points[longest + 1].y) / 2,
			orthogonal: false,
			route: []
		};
	}
	const sourceCentre = centre(source);
	const targetCentre = centre(target);
	if (curveOffset !== 0) {
		const dx = targetCentre.x - sourceCentre.x;
		const dy = targetCentre.y - sourceCentre.y;
		const length = Math.hypot(dx, dy) || 1;
		const c = {
			x: (sourceCentre.x + targetCentre.x) / 2 + -dy / length * curveOffset,
			y: (sourceCentre.y + targetCentre.y) / 2 + dx / length * curveOffset
		};
		const s = outlineIntersection(source, c);
		const t = outlineIntersection(target, c);
		return {
			path: `M ${s.x},${s.y} Q ${c.x},${c.y} ${t.x},${t.y}`,
			labelX: .25 * s.x + .5 * c.x + .25 * t.x,
			labelY: .25 * s.y + .5 * c.y + .25 * t.y,
			orthogonal: false,
			route: []
		};
	}
	if (lineStyle === "straight") {
		const s = outlineIntersection(source, targetCentre);
		const t = outlineIntersection(target, sourceCentre);
		return {
			path: `M ${s.x},${s.y}L ${t.x},${t.y}`,
			labelX: (s.x + t.x) / 2,
			labelY: (s.y + t.y) / 2,
			orthogonal: false,
			route: []
		};
	}
	const [sAt, tAt] = [borderIntersection(source, targetCentre), borderIntersection(target, sourceCentre)];
	const [sSide, tSide] = [sideOf(source, sAt), sideOf(target, tAt)];
	const clear = (r, side, p) => r.below && side === "bottom" ? reach(r, p) : p;
	const [s, t] = [clear(source, sSide, sAt), clear(target, tSide, tAt)];
	const curve = bezier(s, sSide, t, tSide);
	const [from, to] = [s === sAt ? reach(source, s) : s, t === tAt ? reach(target, t) : t];
	if (from !== s) curve.path = curve.path.replace("M", `M${from.x},${from.y} L`);
	if (to !== t) curve.path += ` L${to.x},${to.y}`;
	return curve;
}
// src/ring.ts
var LINE = 1.5;
/** The ring, its left edge at `x` and its middle on `y`. */
var ringPrim = (x, y, colour) => ({
	...prim("circle", {
		className: "c4-proposed",
		cx: x + 3.5,
		cy: y,
		r: (7 - LINE) / 2,
		fill: "none",
		stroke: colour,
		strokeWidth: LINE
	}),
	children: [prim("title", {}, "Proposed")]
});
// src/alongPath.ts
var STEPS = 24;
/** The line as short straight runs. Reads what `edgeGeometry` writes:
absolute M, L, Q and C. */
function flatten(path) {
	const points = [];
	for (const [, command, rest] of path.matchAll(/([MLQC])([^MLQC]*)/g)) {
		const n = (rest.match(/-?\d*\.?\d+(?:e-?\d+)?/gi) ?? []).map(Number);
		const at = (i) => ({
			x: n[i],
			y: n[i + 1]
		});
		if (command === "M" || command === "L") {
			for (let i = 0; i + 1 < n.length; i += 2) points.push(at(i));
			continue;
		}
		const from = points[points.length - 1];
		const third = (end, c) => ({
			x: end.x + (c.x - end.x) * 2 / 3,
			y: end.y + (c.y - end.y) * 2 / 3
		});
		const to = command === "Q" ? at(2) : at(4);
		const [a, b] = command === "Q" ? [third(from, at(0)), third(to, at(0))] : [at(0), at(2)];
		for (let i = 1; i <= STEPS; i += 1) {
			const t = i / STEPS;
			const u = 1 - t;
			const mix = (axis) => u * u * u * from[axis] + 3 * u * u * t * a[axis] + 3 * u * t * t * b[axis] + t * t * t * to[axis];
			points.push({
				x: mix("x"),
				y: mix("y")
			});
		}
	}
	return points;
}
var span = (a, b) => Math.hypot(b.x - a.x, b.y - a.y);
var lengthOf = (points) => points.slice(1).reduce((sum, p, i) => sum + span(points[i], p), 0);
/** The point `distance` along the line, no further than its end. */
function pointAt(points, distance) {
	let left = distance;
	for (let i = 1; i < points.length; i += 1) {
		const [a, b] = [points[i - 1], points[i]];
		const length = span(a, b);
		if (length > 0 && left <= length) {
			const t = left / length;
			return {
				x: a.x + (b.x - a.x) * t,
				y: a.y + (b.y - a.y) * t
			};
		}
		left -= length;
	}
	return points[points.length - 1];
}
// src/boundary.ts
var STROKE = "#90a4ae";
var LABEL_COLOUR = "#546e7a";
var RADIUS = 10;
/** The grey wash of a boundary with no colour of its own. */
var PLAIN_OPACITY = .07;
/** A boundary's own colour, unless a style says how strong: full strength
would bury the elements inside it. */
var WASH_OPACITY = .16;
var INSET = 12;
var SECOND_LINE_SIZE = 10;
var ZONE_RADIUS = 4;
var TAB_HEIGHT = 20;
var TAB_PAD = 10;
var TAB_SIZE = 10.5;
/** A place rather than a part: a network, an account, a security zone
(`c4studio.boundary.style`, PP-365). */
var isZone = (data) => data.notation?.boundaryStyle === "zone";
/** A machine: `c4studio.shape: Node` on a deployment node, or on anything
else drawn round its parts (PP-373). */
var isMachine = (data) => data.notation?.shape === "Node";
/** Where a label goes: the box, or a machine's front face. */
function face(data, box) {
	if (!isMachine(data)) return box;
	const { x, y, width, height } = box;
	return {
		x,
		y: y + 7,
		width: width - 7,
		height: height - 7
	};
}
/** Whether any style draws this boundary's box. */
function isStyledBoundary(data) {
	return Boolean(data.background || data.stroke || data.border || data.strokeWidth !== void 0 || data.notation?.fillOpacity !== void 0 || isHatched(data) || isZone(data) || isMachine(data));
}
var labelAtTop = (data) => isZone(data) || data.notation?.boundaryLabel === "top-left";
/** Room between a boundary's edge and what is inside it. The label's end
has the most. */
function boundaryPads(data) {
	const deep = isMachine(data) ? 7 : 0;
	if (isZone(data)) return {
		top: 44 + deep,
		bottom: 28
	};
	return labelAtTop(data) ? {
		top: 56 + deep,
		bottom: 28
	} : {
		top: 28 + deep,
		bottom: 56
	};
}
function paintOf(data) {
	return {
		fill: data.background || STROKE,
		fillOpacity: data.notation?.fillOpacity ?? (data.background ? WASH_OPACITY : PLAIN_OPACITY),
		stroke: data.stroke || STROKE,
		strokeWidth: data.strokeWidth ?? (isZone(data) ? 1 : 2),
		border: data.border || "Solid"
	};
}
/** A machine's box, with its top and right faces. `scale` as `Outline` has it. */
function machinePrims(data, box, scale, dash) {
	const own = outlineOf("Node");
	const { border, ...paint } = paintOf(data);
	const line = {
		stroke: paint.stroke,
		strokeWidth: scale ? Math.min(paint.strokeWidth, 1.5) : paint.strokeWidth,
		...scale ? dash : dashPaint(border, paint.strokeWidth)
	};
	return [
		prim("path", {
			d: own.path(box, scale),
			...paint,
			...line
		}),
		...shadePrims(own, box, scale),
		prim("path", {
			d: own.lines(box, scale),
			fill: "none",
			...line
		})
	];
}
/** The boundary's box. */
function boundaryPrims(data, box) {
	const prims = plainBoundaryPrims(data, box);
	return isHatched(data) ? hatched(prims, paintOf(data).fill) : prims;
}
function plainBoundaryPrims(data, { x, y, width, height }) {
	const radius = isZone(data) ? ZONE_RADIUS : RADIUS;
	const box = {
		x,
		y,
		width,
		height,
		rx: radius,
		ry: radius
	};
	if (!isStyledBoundary(data)) return [prim("rect", {
		...box,
		fill: "rgba(144,164,174,0.07)",
		stroke: STROKE,
		strokeWidth: 2,
		strokeDasharray: "6 4"
	})];
	const { border, ...paint } = paintOf(data);
	if (isMachine(data)) return machinePrims(data, {
		x,
		y,
		width,
		height
	});
	return [prim("rect", {
		...box,
		...paint,
		...dashPaint(border, paint.strokeWidth)
	})];
}
/** The label's colour: the style's, unless it cannot be read on the wash.
White text chosen for a solid blue box is the usual case. */
function boundaryLabelColour(data) {
	const { fill, fillOpacity } = paintOf(data);
	return [data.textColor, isStyledBoundary(data) ? data.stroke : void 0].find((colour) => Boolean(colour) && readableOn(colour, fill, fillOpacity)) ?? LABEL_COLOUR;
}
/** The colour and strength of a boundary's smaller text: what the style
chose for it when that can be read here, else the label's, fainter. */
function secondPaint(data) {
	const chosen = data.notation?.secondaryColor;
	const { fill, fillOpacity } = paintOf(data);
	return chosen && readableOn(chosen, fill, fillOpacity) ? { fill: chosen } : {
		fill: boundaryLabelColour(data),
		opacity: .85
	};
}
/** The boundary's type and description, cut to `width`. */
function aboutLine(data, width) {
	const meta = boundaryMeta(data);
	const about = [meta ? `[${meta}]` : "", data.description ?? ""].filter(Boolean).join(" ");
	return about && width > 0 ? wrap(about, width, SECOND_LINE_SIZE, 1)[0] ?? "" : "";
}
var tabColour = (data) => data.notation?.tabColor ?? paintOf(data).stroke;
var zoneName = (data) => (data.label ?? "").toUpperCase();
var tabWidth = (data) => measureText(zoneName(data), TAB_SIZE, true) + 20 + (data.marks?.proposed ? 13 : 0);
/** The narrowest a boundary can be and hold its label. */
function boundaryMinWidth(data) {
	return isZone(data) ? Math.ceil(tabWidth(data)) + 40 : boundaryLabelWidth(data);
}
/** A zone's tab, and its type and description beside it. */
function zoneLabel(data, { x, y, width }) {
	const fill = tabColour(data);
	const tab = tabWidth(data);
	const about = aboutLine(data, width - tab - TAB_PAD - 40);
	const second = secondPaint(data);
	const [right, bottom, r] = [
		x + tab,
		y + TAB_HEIGHT,
		isMachine(data) ? 0 : ZONE_RADIUS
	];
	return [
		prim("path", {
			d: `M ${round(x)} ${round(bottom)} V ${round(y + r)} Q ${round(x)} ${round(y)} ${round(x + r)} ${round(y)} H ${round(right)} V ${round(bottom - r)} Q ${round(right)} ${round(bottom)} ${round(right - r)} ${round(bottom)} Z`,
			fill
		}),
		textPrim(zoneName(data), x + TAB_PAD, y + 14, TAB_SIZE, inkOn(fill), { fontWeight: 600 }),
		...data.marks?.proposed ? [ringPrim(right - TAB_PAD - 7, y + 14 - TAB_SIZE * .36, inkOn(fill))] : [],
		...about ? [textPrim(about, right + TAB_PAD, y + 14, SECOND_LINE_SIZE, second.fill, { opacity: second.opacity })] : []
	];
}
/** The boundary's label. */
function boundaryLabelPrims(data, box) {
	const { x, y, width, height } = face(data, box);
	const colour = boundaryLabelColour(data);
	const second = secondPaint(data);
	if (isZone(data)) return zoneLabel(data, {
		x,
		y,
		width,
		height
	});
	const nameEnd = x + INSET + measureText(data.label ?? "", 12, true);
	const ring = (baseline) => data.marks?.proposed ? [ringPrim(nameEnd + 6, baseline - 12 * .35, colour)] : [];
	if (labelAtTop(data)) {
		const about = aboutLine(data, width - 24);
		return [
			...ring(y + 20),
			textPrim(data.label ?? "", x + INSET, y + 20, 12, colour, { fontWeight: 600 }),
			...about ? [textPrim(about, x + INSET, y + 35, SECOND_LINE_SIZE, second.fill, { opacity: second.opacity })] : []
		];
	}
	const meta = boundaryMeta(data);
	return [...ring(y + height - 9), {
		...textPrim(data.label ?? "", x + INSET, y + height - 9, 12, colour, { fontWeight: 600 }),
		children: meta ? [prim("tspan", {
			fontWeight: 400,
			fontStyle: "italic",
			opacity: second.opacity === void 0 ? void 0 : String(second.opacity),
			fill: second.fill === colour ? void 0 : second.fill,
			dx: data.marks?.proposed ? 13 : void 0
		}, ` [${meta}]`)] : []
	}];
}
/** Where a title's words are, a zone's tab included. */
function boundaryTitleBoxes(data, box) {
	const { x, y, width, height } = face(data, box);
	const row = (left, baseline, size, length) => ({
		x: left - 4,
		y: baseline - size - 1,
		width: length + 8,
		height: size + 6
	});
	const small = (left, baseline, room) => {
		const about = aboutLine(data, room);
		return about ? [row(left, baseline, SECOND_LINE_SIZE, measureText(about, SECOND_LINE_SIZE))] : [];
	};
	if (isZone(data)) {
		const tab = tabWidth(data);
		return [{
			x,
			y,
			width: tab,
			height: TAB_HEIGHT
		}, ...small(x + tab + TAB_PAD, y + 14, width - tab - TAB_PAD - 40)];
	}
	const ring = data.marks?.proposed ? 13 : 0;
	if (labelAtTop(data)) {
		const name = measureText(data.label ?? "", 12, true) + ring;
		return [row(x + INSET, y + 20, 12, name), ...small(x + INSET, y + 35, width - 24)];
	}
	const length = boundaryLabelWidth(data) - 24 + ring;
	return [row(x + INSET, y + height - 9, 12, length)];
}
/** The colour behind a title: the boundary's wash over those of the ones it
is in, outermost first, on `canvas`. None where a hatch is drawn, which a
plate would cut a hole in. */
function titleBackground(chain, canvas = "#ffffff") {
	if (chain.some(isHatched)) return void 0;
	let under = channels(canvas);
	for (const data of chain) {
		const { fill, fillOpacity } = paintOf(data);
		const over = channels(fill);
		if (!over) return void 0;
		const strength = fillOpacity * (Math.min(Math.max(data.opacity ?? 100, 0), 100) / 100);
		under = under.map((c, i) => c + (over[i] - c) * strength);
	}
	return `#${under.map((c) => Math.round(c).toString(16).padStart(2, "0")).join("")}`;
}
/** What a title is on when it is drawn over the lines. A zone's name has its
tab already. */
function titlePlatePrims(data, box, background) {
	if (!background) return [];
	return boundaryTitleBoxes(data, box).slice(isZone(data) ? 1 : 0).map((plate) => prim("rect", {
		...plate,
		fill: background
	}));
}
/** Whether a line drawn as `path` runs through a title. */
function crossesTitle(path, data, box) {
	const points = flatten(path);
	return boundaryTitleBoxes(data, box).some((area) => points.slice(1).some((to, i) => meets(points[i], to, area)));
}
/** Whether the straight run from `a` to `b` touches `area`. */
function meets(a, b, area) {
	let [from, to] = [0, 1];
	for (const [start, step, low, high] of [[
		a.x,
		b.x - a.x,
		area.x,
		area.x + area.width
	], [
		a.y,
		b.y - a.y,
		area.y,
		area.y + area.height
	]]) {
		if (step === 0) {
			if (start < low || start > high) return false;
			continue;
		}
		const [t, u] = [(low - start) / step, (high - start) / step];
		from = Math.max(from, Math.min(t, u));
		to = Math.min(to, Math.max(t, u));
	}
	return from <= to;
}
/** What the legend shows for a boundary: `size` square, at `x`,`y`. */
function boundarySwatchPrims(entry, x, y, size) {
	const data = {
		...entry,
		background: entry.colour
	};
	const box = {
		x,
		y,
		width: size,
		height: size,
		rx: 3
	};
	if (!data.stroke) return [prim("rect", {
		...box,
		fill: "none",
		stroke: STROKE,
		strokeWidth: 1.5,
		strokeDasharray: "3 2"
	})];
	const { border, ...paint } = paintOf(data);
	const dash = swatchDash(border, Math.min(paint.strokeWidth, 2));
	if (isMachine(data)) return machinePrims(data, {
		x,
		y,
		width: size,
		height: size
	}, .45, dash);
	const prims = [...isZone(data) ? [prim("rect", {
		x,
		y,
		width: size * .6,
		height: size * .35,
		fill: tabColour(data)
	})] : [], prim("rect", {
		...box,
		...paint,
		strokeWidth: Math.min(paint.strokeWidth, 2),
		...dash
	})];
	return isHatched(data) ? hatched(prims, paint.fill) : prims;
}
// src/layoutElk.ts
var ELK_DIRECTIONS = {
	TB: "DOWN",
	BT: "UP",
	LR: "RIGHT",
	RL: "LEFT"
};
/**
* Lay the graph out with ELK.
*
* One pass over the whole hierarchy (`INCLUDE_CHILDREN`), so a line
* between two deeply nested elements is placed knowing where both ends
* are — the recursive dagre layout only ever sees one level at a time.
* Edge labels are given their drawn size, so ranks are spread far enough
* apart for the labels to sit between them.
*
* A boundary with a `c4studio.autolayout` hint (node data
* `rankDirection`) is the exception: it, and everything inside it, is laid
* out level by level in its own direction, as the dagre engine lays out
* every boundary.
*/
async function elkPlacement(nodes, edges, direction, spacing, 
/** Room at a boundary's sides; above and below, see `boundaryPads`. */
sidePadding, elk) {
	const childrenOf = /* @__PURE__ */ new Map();
	const parentOf = /* @__PURE__ */ new Map();
	for (const node of nodes) {
		const key = node.parentNode ?? void 0;
		if (node.parentNode) parentOf.set(node.id, node.parentNode);
		const siblings = childrenOf.get(key) ?? [];
		siblings.push(node);
		childrenOf.set(key, siblings);
	}
	const spacingOptions = {
		"elk.spacing.nodeNode": String(spacing.nodeSeparation),
		"elk.layered.spacing.nodeNodeBetweenLayers": String(Math.round(spacing.rankSeparation / 2)),
		"elk.spacing.edgeNode": "24",
		"elk.spacing.edgeEdge": "16",
		"elk.spacing.edgeLabel": "4"
	};
	const runOptions = {
		...spacingOptions,
		"elk.algorithm": "layered",
		"elk.edgeRouting": "ORTHOGONAL",
		"elk.edgeLabels.inline": "true",
		"elk.layered.nodePlacement.strategy": "NETWORK_SIMPLEX"
	};
	function hintOf(id) {
		const hint = (byId.get(id)?.data)?.rankDirection;
		return hint === "TB" || hint === "BT" || hint === "LR" || hint === "RL" ? hint : void 0;
	}
	const byId = new Map(nodes.map((n) => [n.id, n]));
	const isGroup = (id) => (childrenOf.get(id)?.length ?? 0) > 0;
	const separate = /* @__PURE__ */ new Set();
	const markSeparate = (id) => {
		separate.add(id);
		for (const child of childrenOf.get(id) ?? []) if (isGroup(child.id)) markSeparate(child.id);
	};
	const findHinted = (parentId) => {
		for (const child of childrenOf.get(parentId) ?? []) {
			if (!isGroup(child.id)) continue;
			if (hintOf(child.id) !== void 0) markSeparate(child.id);
			else findHinted(child.id);
		}
	};
	findHinted(void 0);
	/** Ancestors of `id`, nearest first, ending with `undefined` (the root). */
	const ancestors = (id) => {
		const chain = [];
		for (let at = parentOf.get(id); at !== void 0; at = parentOf.get(at)) chain.push(at);
		chain.push(void 0);
		return chain;
	};
	const leafSize = (node) => {
		const width = Number(node.style?.width) || nodeWidth(node.data ?? {});
		return {
			width,
			height: Number(node.style?.height) || nodeDrawnBox(node.data ?? {}, width).height
		};
	};
	const elkNodes = /* @__PURE__ */ new Map();
	const under = /* @__PURE__ */ new Map();
	function build(node, around) {
		const children = childrenOf.get(node.id);
		if (!children || children.length === 0) {
			const leaf = {
				id: node.id,
				...leafSize(node)
			};
			const data = node.data ?? {};
			if (textBelow(data)) {
				const shape = shapeBox(data, {
					x: 0,
					y: 0,
					...leaf
				});
				const height = shape.y + shape.height;
				const own = {
					id: node.id,
					width: shape.width,
					height,
					labels: [{
						text: data.label ?? "",
						width: leaf.width,
						height: leaf.height - height
					}],
					layoutOptions: {
						"elk.nodeLabels.placement": "[H_CENTER, V_BOTTOM, OUTSIDE]",
						"elk.spacing.labelNode": "0"
					}
				};
				under.set(node.id, {
					...leaf,
					x: shape.x
				});
				elkNodes.set(node.id, own);
				return own;
			}
			elkNodes.set(node.id, leaf);
			return leaf;
		}
		const own = separate.has(node.id) ? hintOf(node.id) ?? around : around;
		const labelWidth = boundaryMinWidth(node.data ?? {});
		const pads = boundaryPads(node.data ?? {});
		const swapped = !separate.has(node.id) && (own === "TB" || own === "BT");
		const group = {
			id: node.id,
			layoutOptions: {
				...separate.has(node.id) ? {
					...runOptions,
					"elk.hierarchyHandling": "SEPARATE_CHILDREN",
					"elk.direction": ELK_DIRECTIONS[own]
				} : spacingOptions,
				"elk.padding": `[top=${pads.top},left=${sidePadding},bottom=${pads.bottom},right=${sidePadding}]`,
				"elk.nodeSize.constraints": "MINIMUM_SIZE",
				"elk.nodeSize.minimum": swapped ? `(0,${labelWidth})` : `(${labelWidth},0)`,
				"elk.contentAlignment": "H_CENTER V_TOP"
			},
			children: children.map((child) => build(child, own))
		};
		elkNodes.set(node.id, group);
		return group;
	}
	const graph = {
		id: "__root__",
		layoutOptions: {
			...runOptions,
			"elk.direction": ELK_DIRECTIONS[direction],
			"elk.hierarchyHandling": "INCLUDE_CHILDREN",
			"elk.padding": "[top=0,left=0,bottom=0,right=0]",
			"elk.json.edgeCoords": "ROOT"
		},
		children: (childrenOf.get(void 0) ?? []).map((n) => build(n, direction)),
		edges: []
	};
	const lifted = /* @__PURE__ */ new Set();
	for (const edge of edges) {
		if (!byId.has(edge.source) || !byId.has(edge.target)) continue;
		const sourceUp = ancestors(edge.source);
		const targetUp = ancestors(edge.target);
		if (edge.source === edge.target) continue;
		if (sourceUp.includes(edge.target) || targetUp.includes(edge.source)) continue;
		const common = sourceUp.find((id) => targetUp.includes(id));
		const run = common !== void 0 && separate.has(common) ? common : void 0;
		const lift = (end, up) => {
			const opaque = up.slice(0, up.indexOf(run)).filter((id) => id !== void 0 && separate.has(id));
			return opaque.length > 0 ? opaque[opaque.length - 1] : end;
		};
		const source = lift(edge.source, sourceUp);
		const target = lift(edge.target, targetUp);
		if (source === target) continue;
		if (source !== edge.source || target !== edge.target) lifted.add(edge.id);
		const label = edge.data ?? {};
		const box = hasLabel(label) ? edgeLabelLayout(label) : void 0;
		const container = run === void 0 ? graph : elkNodes.get(run);
		(container.edges ??= []).push({
			id: edge.id,
			sources: [source],
			targets: [target],
			...box ? { labels: [{
				text: label.label ?? "",
				width: box.width,
				height: box.height
			}] } : {}
		});
	}
	const laid = await elk.layout(graph);
	const positions = /* @__PURE__ */ new Map();
	const groupSizes = /* @__PURE__ */ new Map();
	const boxes = /* @__PURE__ */ new Map();
	const routes = /* @__PURE__ */ new Map();
	const walk = (parent, originX, originY) => {
		for (const edge of parent.edges ?? []) {
			if (lifted.has(edge.id) || !edge.sections || edge.sections.length === 0) continue;
			const points = edge.sections.flatMap((section, i) => [
				...i === 0 ? [section.startPoint] : [],
				...section.bendPoints ?? [],
				section.endPoint
			]);
			const label = edge.labels?.[0];
			routes.set(edge.id, {
				points,
				...label && label.x !== void 0 && label.y !== void 0 ? { label: {
					x: label.x,
					y: label.y
				} } : {}
			});
		}
		for (const child of parent.children ?? []) {
			const whole = under.get(child.id);
			const x = (child.x ?? 0) - (whole?.x ?? 0);
			const y = child.y ?? 0;
			positions.set(child.id, {
				x,
				y
			});
			boxes.set(child.id, {
				x: originX + x,
				y: originY + y,
				width: whole?.width ?? child.width ?? 0,
				height: whole?.height ?? child.height ?? 0
			});
			if (child.children && child.children.length > 0) groupSizes.set(child.id, {
				width: child.width ?? 0,
				height: child.height ?? 0
			});
			walk(child, originX + x, originY + y);
		}
	};
	walk(laid, 0, 0);
	return {
		positions,
		groupSizes,
		boxes,
		routes
	};
}
// src/layout.ts
var BOUNDARY_PAD_X = 28;
var DEFAULT_RANK_SEPARATION = 90;
var DEFAULT_NODE_SEPARATION = 60;
var TITLE_OFFSET = 64;
var LEGEND_OFFSET = 48;
/**
* The space a node needs, measured from its own text rather than assumed.
*
* A flat height here was the reason a long name pushed its rendered box
* into the rank below: the web app grows `.node` around its content, and
* dagre was never told.
*/
function nodeSize(node) {
	return nodeBox(node.data ?? {});
}
/** The box as it is drawn. */
function drawnSize(node) {
	const data = node.data ?? {};
	const width = nodeWidth(data);
	return {
		width,
		height: nodeDrawnBox(data, width).height
	};
}
var LAYOUT_ENGINES = ["dagre", "elk"];
/** A layout engine name from untrusted input, or undefined if it is none. */
function asLayoutEngine(value) {
	return LAYOUT_ENGINES.find((engine) => engine === value);
}
function dagreLevel(items, edges, direction, spacing) {
	const g = new import_dagre.default.graphlib.Graph();
	g.setDefaultEdgeLabel(() => ({}));
	g.setGraph({
		rankdir: direction,
		nodesep: spacing?.nodeSeparation ?? DEFAULT_NODE_SEPARATION,
		ranksep: spacing?.rankSeparation ?? DEFAULT_RANK_SEPARATION
	});
	for (const item of items) g.setNode(item.id, { ...item.size });
	for (const edge of edges) g.setEdge(edge.source, edge.target);
	import_dagre.default.layout(g);
	const positions = /* @__PURE__ */ new Map();
	for (const item of items) {
		const pos = g.node(item.id);
		positions.set(item.id, {
			x: pos.x - item.size.width / 2,
			y: pos.y - item.size.height / 2
		});
	}
	return positions;
}
var GRID_ASPECT = 1.6;
var LONGEST_LINE = 3;
/**
* Place boxes nothing joins in rows, in the order given (PP-409). An engine
* that ranks by relationships has one rank to put them in: a single line.
*/
function gridLevel(items, gap, left) {
	const tracksOf = (columns) => {
		const widths = [];
		const heights = [];
		items.forEach(({ size }, index) => {
			const [column, row] = [index % columns, Math.floor(index / columns)];
			widths[column] = Math.max(widths[column] ?? 0, size.width);
			heights[row] = Math.max(heights[row] ?? 0, size.height);
		});
		return {
			widths,
			heights
		};
	};
	const total = (tracks) => tracks.reduce((a, b) => a + b, gap * (tracks.length - 1));
	const misfit = (columns) => {
		const { widths, heights } = tracksOf(columns);
		const ratio = total(widths) / total(heights) / GRID_ASPECT;
		return Math.max(ratio, 1 / ratio);
	};
	let columns = 1;
	for (let more = 2; more <= items.length; more += 1) if (misfit(more) < misfit(columns)) columns = more;
	const { widths, heights } = tracksOf(columns);
	const start = (tracks, index) => tracks.slice(0, index).reduce((a, b) => a + b + gap, 0);
	return new Map(items.map(({ id, size }, index) => {
		const column = index % columns;
		const inset = left ? 0 : (widths[column] - size.width) / 2;
		return [id, {
			x: start(widths, column) + inset,
			y: start(heights, Math.floor(index / columns))
		}];
	}));
}
/** Whether a relationship joins two of the boxes, so there is an order to show. */
function anyJoined(nodes, edges) {
	const ids = new Set(nodes.map((node) => node.id));
	return edges.some((e) => e.source !== e.target && ids.has(e.source) && ids.has(e.target));
}
/** Parent/child indices over the node list. */
function buildHierarchy(nodes) {
	const parentOf = /* @__PURE__ */ new Map();
	const childrenOf = /* @__PURE__ */ new Map();
	for (const node of nodes) {
		if (node.parentNode) parentOf.set(node.id, node.parentNode);
		const key = node.parentNode ?? void 0;
		const siblings = childrenOf.get(key) ?? [];
		siblings.push(node);
		childrenOf.set(key, siblings);
	}
	return {
		parentOf,
		childrenOf
	};
}
/**
* The ancestor of `id` that is a direct child of `parentId`, or undefined
* when `id` does not live under `parentId` at all.
*/
function ancestorAtLevel(id, parentId, parentOf) {
	let current = id;
	while (current !== void 0) {
		const parent = parentOf.get(current);
		if (parent === parentId || parent === void 0 && parentId === void 0) return current;
		current = parent;
	}
}
/**
* `layoutGraph`, keeping the lines as well as the boxes. ELK routes each
* line round the boxes and places its label clear of them; dagre's
* level-by-level layout has no such routes to give, so its lines stay
* the automatic ones.
*/
async function layoutGraphWithRoutes(nodes, edges, direction = "TB", options) {
	if (!anyJoined(nodes, edges)) return {
		nodes: layoutByLevel(nodes, [], direction, options, true),
		routes: /* @__PURE__ */ new Map()
	};
	if (options?.engine === "elk") {
		const placed = await layoutWithElk(nodes, edges, direction, options);
		if (placed) return placed;
	}
	return {
		nodes: layoutByLevel(nodes, edges, direction, options),
		routes: /* @__PURE__ */ new Map()
	};
}
/**
* An edge after a fresh layout. A route you made by hand wins — one
* re-routed by dragging, or with bend points of its own; otherwise it
* takes the layout's route and label place, and a route left over from an
* earlier ELK layout goes, since the boxes it went round have moved.
*/
function withLayoutRoute(edge, route) {
	if (edge.routing === "orthogonal" || edge.routing === void 0 && (edge.waypoints?.length ?? 0) > 0) return edge;
	if (route) return {
		...edge,
		waypoints: route.waypoints,
		routing: "elk",
		labelOffset: route.labelOffset
	};
	return edge.routing === "elk" ? withoutLayoutRoute(edge) : edge;
}
/** The edge with an ELK route, and the label place that came with it, gone. */
function withoutLayoutRoute(edge) {
	if (edge.routing !== "elk") return edge;
	return {
		...edge,
		waypoints: void 0,
		routing: void 0,
		labelOffset: void 0
	};
}
/**
* ELK's lines as sidecar routes. The corners are ELK's bend points; its
* start and end are left to `orthogonalRoute`, which joins a route to its
* boxes on every render, so the route still meets a box that is resized
* by a pixel. A straight line gets one corner, its midpoint, which keeps
* it where ELK put it rather than on the boxes' centre line.
*/
function elkRoutes(placement, nodes, edges) {
	const dataOf = new Map(nodes.map((n) => [n.id, n.data ?? {}]));
	const routes = /* @__PURE__ */ new Map();
	for (const edge of edges) {
		const drawn = placement.routes.get(edge.id);
		const [source, target] = [edge.source, edge.target].map((id) => {
			const box = placement.boxes.get(id);
			return box && nodeEnd(box, dataOf.get(id) ?? {});
		});
		if (!drawn || !source || !target || drawn.points.length < 2) continue;
		const points = drawn.points;
		const inner = points.slice(1, -1);
		const waypoints = (inner.length > 0 ? inner : [{
			x: (points[0].x + points[1].x) / 2,
			y: (points[0].y + points[1].y) / 2
		}]).map((p) => [Math.round(p.x), Math.round(p.y)]);
		let labelOffset;
		const label = edge.data ?? {};
		if (drawn.label && hasLabel(label)) {
			const box = edgeLabelLayout(label);
			const at = edgeGeometry({
				source,
				target,
				waypoints,
				routing: "elk"
			});
			const dx = Math.round(drawn.label.x + box.width / 2 - at.labelX);
			const dy = Math.round(drawn.label.y + box.height / 2 - at.labelY);
			if (dx || dy) labelOffset = [dx, dy];
		}
		routes.set(edge.id, {
			waypoints,
			...labelOffset ? { labelOffset } : {}
		});
	}
	return routes;
}
/**
* The ELK engine, or null when elkjs cannot be had here — the caller
* then lays the graph out with dagre rather than not at all.
*/
async function layoutWithElk(nodes, edges, direction, options) {
	if (!options.loadElk) {
		console.warn("c4studio: ELK layout is not available here; using dagre");
		return null;
	}
	let placement;
	try {
		placement = await elkPlacement(nodes, edges, direction, {
			rankSeparation: options.rankSeparation ?? DEFAULT_RANK_SEPARATION,
			nodeSeparation: options.nodeSeparation ?? DEFAULT_NODE_SEPARATION
		}, BOUNDARY_PAD_X, await options.loadElk());
	} catch (error) {
		console.warn(`c4studio: ELK layout failed (${error instanceof Error ? error.message : String(error)}); using dagre`);
		return null;
	}
	return {
		nodes: nodes.map((node) => {
			const size = placement.groupSizes.get(node.id);
			return {
				...node,
				position: placement.positions.get(node.id) ?? {
					x: 0,
					y: 0
				},
				...size ? { style: {
					...node.style,
					...size
				} } : {}
			};
		}),
		routes: elkRoutes(placement, nodes, edges)
	};
}
/** dagre one level at a time or, with nothing joined, a `grid` at each. */
function layoutByLevel(nodes, edges, direction, spacing, grid = false) {
	const { parentOf, childrenOf } = buildHierarchy(nodes);
	const positions = /* @__PURE__ */ new Map();
	const groupSizes = /* @__PURE__ */ new Map();
	const byId = new Map(nodes.map((node) => [node.id, node]));
	const boxOf = grid ? drawnSize : nodeSize;
	const sizeOf = (node) => groupSizes.get(node.id) ?? boxOf(node);
	const labelWidthOf = (id) => {
		const boundary = id === void 0 ? void 0 : byId.get(id);
		return boundary ? boundaryMinWidth(boundary.data ?? {}) : 0;
	};
	function hintOf(parentId) {
		if (parentId === void 0) return void 0;
		const hint = (byId.get(parentId)?.data)?.rankDirection;
		return hint === "TB" || hint === "BT" || hint === "LR" || hint === "RL" ? hint : void 0;
	}
	function edgesAtLevel(parentId) {
		const seen = /* @__PURE__ */ new Set();
		const lifted = [];
		for (const edge of edges) {
			const source = ancestorAtLevel(edge.source, parentId, parentOf);
			const target = ancestorAtLevel(edge.target, parentId, parentOf);
			if (!source || !target || source === target) continue;
			const key = `${source}->${target}`;
			if (seen.has(key)) continue;
			seen.add(key);
			lifted.push({
				source,
				target
			});
		}
		return lifted;
	}
	/** Lay out the children of `parentId`; returns the resulting group size. */
	function layoutLevel(parentId) {
		const children = childrenOf.get(parentId) ?? [];
		for (const child of children) if (childrenOf.has(child.id)) groupSizes.set(child.id, layoutLevel(child.id));
		const items = children.map((c) => ({
			id: c.id,
			size: sizeOf(c)
		}));
		const hint = hintOf(parentId);
		const laidOut = grid && !hint && children.length > LONGEST_LINE ? gridLevel(items, spacing?.nodeSeparation ?? DEFAULT_NODE_SEPARATION, children.some((child) => childrenOf.has(child.id))) : dagreLevel(items, edgesAtLevel(parentId), hint ?? direction, spacing);
		let maxX = 0;
		let maxY = 0;
		let minX = Number.POSITIVE_INFINITY;
		let minY = Number.POSITIVE_INFINITY;
		for (const child of children) {
			const pos = laidOut.get(child.id);
			const size = sizeOf(child);
			minX = Math.min(minX, pos.x);
			minY = Math.min(minY, pos.y);
			maxX = Math.max(maxX, pos.x + size.width);
			maxY = Math.max(maxY, pos.y + size.height);
		}
		if (children.length === 0) minX = minY = maxX = maxY = 0;
		const content = maxX - minX + 56;
		const width = Math.max(content, labelWidthOf(parentId));
		const offsetX = parentId === void 0 ? 0 : BOUNDARY_PAD_X - minX + (width - content) / 2;
		const pads = boundaryPads(parentId && byId.get(parentId)?.data || {});
		const offsetY = parentId === void 0 ? 0 : pads.top - minY;
		for (const child of children) {
			const pos = laidOut.get(child.id);
			positions.set(child.id, {
				x: pos.x + offsetX,
				y: pos.y + offsetY
			});
		}
		return {
			width,
			height: maxY - minY + pads.top + pads.bottom
		};
	}
	layoutLevel(void 0);
	return nodes.map((node) => {
		const size = groupSizes.get(node.id);
		return {
			...node,
			position: positions.get(node.id) ?? {
				x: 0,
				y: 0
			},
			...size ? { style: {
				...node.style,
				...size
			} } : {}
		};
	});
}
/**
* Whether a graph has to be laid out afresh rather than from its stored
* positions: some node has none, and it is not a boundary around other
* nodes. A boundary is fitted around its children by
* `normalizeStoredPositions`, so it needs no position of its own — which
* is how a Structurizr JSON layout arrives, since Structurizr stores none
* for boundaries (PP-220).
*/
function needsAutoLayout(nodes) {
	const parents = new Set(nodes.map((n) => n.parentId).filter(Boolean));
	return nodes.some((n) => !n.position && !parents.has(n.id));
}
/**
* Adapt stored (absolute) positions to React Flow's nested-node model.
*
* Stored layouts are absolute — they predate boundaries — while a child of
* a boundary is positioned relative to it. Boundaries without a stored
* size are re-derived from their children's bounding box.
*
* Nesting is handled to any depth, innermost first, because every level
* has to be measured before the level above it can be. It used to give up
* and re-run auto-layout as soon as one boundary sat inside another, which
* is *every grouped container view* — so arranging such a diagram, saving
* it and reloading quietly threw the arrangement away (PP-181).
*
* Async despite doing no asynchronous work: it stands in for
* `layoutGraph`, whose engine is swappable and may well be.
*/
/**
* Where the title and legend go: above and below the laid-out diagram.
*
* Computed from the real nodes only, then the chrome is appended — it must
* never take part in the layout it describes, nor be saved as if it were a
* model element.
*/
function chromePlacement(nodes) {
	let minX = Number.POSITIVE_INFINITY;
	let minY = Number.POSITIVE_INFINITY;
	let maxY = Number.NEGATIVE_INFINITY;
	for (const node of nodes) {
		const height = Number(node.style?.height ?? nodeSize(node).height);
		minX = Math.min(minX, node.position.x);
		minY = Math.min(minY, node.position.y);
		maxY = Math.max(maxY, node.position.y + height);
	}
	if (!Number.isFinite(minX)) return {
		title: {
			x: 0,
			y: 0
		},
		legend: {
			x: 0,
			y: 0
		}
	};
	return {
		title: {
			x: minX,
			y: minY - TITLE_OFFSET
		},
		legend: {
			x: minX,
			y: maxY + LEGEND_OFFSET
		}
	};
}
async function normalizeStoredPositions(nodes, edges) {
	const { parentOf, childrenOf } = buildHierarchy(nodes);
	if (childrenOf.size <= 1) return nodes;
	const nodesById = new Map(nodes.map((n) => [n.id, n]));
	/** Depth of each node, so boundaries can be measured innermost first. */
	const depthOf = (id) => {
		let depth = 0;
		let parent = parentOf.get(id);
		while (parent !== void 0) {
			depth += 1;
			parent = parentOf.get(parent);
		}
		return depth;
	};
	const boxes = /* @__PURE__ */ new Map();
	const parents = [...childrenOf.keys()].filter((id) => id !== void 0);
	parents.sort((a, b) => depthOf(b) - depthOf(a));
	const ownSize = (node) => {
		const width = Number(node.style?.width);
		const height = Number(node.style?.height);
		return width > 0 && height > 0 ? {
			width,
			height
		} : nodeSize(node);
	};
	const absoluteSize = (node) => boxes.get(node.id)?.size ?? ownSize(node);
	for (const parentId of parents) {
		const children = childrenOf.get(parentId) ?? [];
		const boundary = nodesById.get(parentId);
		const storedWidth = Number(boundary?.style?.width);
		const storedHeight = Number(boundary?.style?.height);
		if (boundary && storedWidth > 0 && storedHeight > 0) {
			boxes.set(parentId, {
				position: boundary.position,
				size: {
					width: storedWidth,
					height: storedHeight
				}
			});
			continue;
		}
		let minX = Number.POSITIVE_INFINITY;
		let minY = Number.POSITIVE_INFINITY;
		let maxX = Number.NEGATIVE_INFINITY;
		let maxY = Number.NEGATIVE_INFINITY;
		for (const child of children) {
			const position = boxes.get(child.id)?.position ?? child.position;
			const size = absoluteSize(child);
			minX = Math.min(minX, position.x);
			minY = Math.min(minY, position.y);
			maxX = Math.max(maxX, position.x + size.width);
			maxY = Math.max(maxY, position.y + size.height);
		}
		if (!Number.isFinite(minX)) continue;
		const content = maxX - minX + 56;
		const width = Math.max(content, boundary ? boundaryMinWidth(boundary.data ?? {}) : 0);
		const pads = boundaryPads(boundary?.data ?? {});
		boxes.set(parentId, {
			position: {
				x: minX - BOUNDARY_PAD_X - (width - content) / 2,
				y: minY - pads.top
			},
			size: {
				width,
				height: maxY - minY + pads.top + pads.bottom
			}
		});
	}
	if (boxes.size === 0) return nodes;
	return nodes.map((node) => {
		const box = boxes.get(node.id);
		const absolute = box?.position ?? node.position;
		const parentBox = node.parentNode ? boxes.get(node.parentNode) : void 0;
		const position = parentBox ? {
			x: absolute.x - parentBox.position.x,
			y: absolute.y - parentBox.position.y
		} : absolute;
		return {
			...node,
			position,
			...box ? { style: {
				...node.style,
				...box.size
			} } : {}
		};
	});
}
/** A wordmark can be very wide; past this it would crowd the title out. */
var LOGO_MAX_WIDTH = 240;
/** Drawn width for a logo of this aspect, at `LOGO_HEIGHT`. */
function logoWidth(logo) {
	const aspect = logo.aspect && logo.aspect > 0 ? logo.aspect : 1;
	return Math.min(28 * aspect, LOGO_MAX_WIDTH);
}
// src/notes.ts
/** `Order Service → Kafka: Publishes events [Avro]`, leaving out the
parts a relationship does not have. */
function noteLine(relationship) {
	const ends = `${relationship.source} → ${relationship.target}`;
	const description = relationship.description ? `: ${relationship.description}` : "";
	const technology = relationship.technology ? ` [${relationship.technology}]` : "";
	const facts = Object.entries(relationship.properties ?? {}).map(([key, value]) => `${key}: ${value}`).join(", ");
	return `${ends}${description}${technology}${facts ? ` (${facts})` : ""}`;
}
/** The marker as the line's label prints it. */
var noteMarker = (marker) => `[${marker}]`;
/** The size of a reference's disc in the key: a line of its text. */
var KEY_DISC = 13;
/** How wide a note's marker is in the key. */
var markerWidthOf = (note, size) => note.reference ? KEY_DISC : measureText(noteMarker(note.marker), size, true);
/** A numbered disc on `cx`,`cy`: white, ringed in `colour` (PP-382). */
function refDisc(number, cx, cy, radius, colour) {
	const ring = radius / 6;
	const size = radius * 1.1;
	return [group({ className: "c4-ref" }, [prim("circle", {
		cx,
		cy,
		r: radius - ring / 2,
		fill: "#ffffff",
		stroke: colour,
		strokeWidth: ring
	}), textPrim(String(number), cx, cy + size * .36, size, "#111827", {
		fontWeight: 600,
		textAnchor: "middle"
	})])];
}
/** The disc before a reference in the key, in the first line's box. */
var keyDisc = (note, x, y) => refDisc(note.marker, x + KEY_DISC / 2, y + KEY_DISC / 2, KEY_DISC / 2, "#44546f");
// src/perspective.ts
/** Swatch colour for a value that no `Perspective:` style painted. */
var UNSTYLED_COLOUR = "#90a4ae";
/** Swatch colour for the row explaining what faded out. */
var FADED_COLOUR = "#d7dce1";
/** Opacity, as a Structurizr percentage, for what lacks the perspective.
The renderers already fade a node or an edge by this, so the overlay
needs no separate notion of "faded". */
var FADED_OPACITY = 10;
/**
* A perspective with its live value applied, when one has been read.
*
* A dynamic perspective's `value` in the model is whatever the author
* last typed — usually nothing. What belongs on the badge is what the
* server read from its `url`, so the two are reconciled in one place
* rather than at each of the three that paint a perspective.
*/
function withLiveValue(perspective, live) {
	const value = perspective.url ? live?.[perspective.url] : void 0;
	return value === void 0 ? perspective : {
		...perspective,
		value
	};
}
/** The named perspective on a node's or edge's data, if it carries one. */
function find(perspectives, name, live) {
	const found = perspectives?.find((p) => p.name === name);
	return found && withLiveValue(found, live);
}
/**
* A row's wording: the perspective's value, or its name when it has none.
*
* A perspective is free to carry only a description (`security "PII
* encrypted at rest"`), and every such item then lands on one row saying
* which perspective it is — still the answer to "what is highlighted".
*/
function labelFor(perspective, name) {
	return perspective.value || name;
}
/**
* Legend rows for the perspective being shown, replacing the style rows.
*
* One row per distinct value carried by something on the diagram —
* elements first, then relationships, each in the order they appear so
* repeated renders stay stable — plus a final row for what faded, when
* anything did. A value that no `Perspective:` style painted gets a
* neutral swatch: the items keep their own colours, so no single colour
* would be telling the truth, and the row is then saying which items
* carry the value rather than what colour means what.
*
* @param nodes Graph nodes, carrying their perspectives.
* @param edges Graph edges, carrying theirs.
* @param name The perspective being shown.
* @param live Values read from perspective URLs, keyed by URL.
* @param fadedLabel The faded row's wording, for an overlay that is not
*   a model perspective and has better words than "Not in <name>" — the
*   Studio's impact overlay (PP-193).
* @returns Rows in the same shape the legend already renders.
*/
function perspectiveLegendEntries(nodes, edges, name, live, fadedLabel) {
	const entries = [];
	const seen = /* @__PURE__ */ new Set();
	let anyFaded = false;
	for (const node of nodes) {
		if (node.type !== "element") continue;
		const shown = find(node.data.perspectives, name, live);
		if (!shown) {
			anyFaded = true;
			continue;
		}
		const label = labelFor(shown, name);
		const colour = shown.background ?? UNSTYLED_COLOUR;
		const key = `element:${label}:${colour}`;
		if (seen.has(key)) continue;
		seen.add(key);
		entries.push({
			kind: "element",
			label,
			colour,
			shape: "RoundedBox",
			border: ""
		});
	}
	for (const edge of edges) {
		const shown = find(edge.data?.perspectives, name, live);
		if (!shown) {
			anyFaded = true;
			continue;
		}
		const label = labelFor(shown, name);
		const key = `relationship:${label}:${shown.color ?? ""}`;
		if (seen.has(key)) continue;
		seen.add(key);
		entries.push({
			kind: "relationship",
			label,
			...shown.color ? { colour: shown.color } : {}
		});
	}
	if (anyFaded) entries.push({
		kind: "element",
		label: fadedLabel ?? `Not in ${name}`,
		colour: FADED_COLOUR,
		shape: "RoundedBox",
		border: ""
	});
	return entries;
}
/**
* A payload repainted for one perspective, as the viewer paints it.
*
* Everything that carries the perspective keeps its place and takes the
* `Perspective:` style's colours (when one matched) plus a badge showing
* its value; everything else — boundaries included, once anything has
* faded — drops to `FADED_OPACITY`. The legend is rebuilt from the
* values, for the reason at the top of this file.
*
* Expressed as a transform of the payload rather than as painting rules
* so the SVG emitter needs no notion of perspectives at all: fading is
* the `opacity` it already honours, and recolouring is the `background`
* it already reads.
*
* @param payload The graph payload as the server built it.
* @param name The perspective to show.
* @returns A new payload; the original is not modified.
*/
function applyPerspective(payload, name) {
	const entries = perspectiveLegendEntries(payload.nodes.map((node) => ({
		type: node.data.kind === "boundary" ? "boundary" : "element",
		data: node.data
	})), payload.edges.map((edge) => ({ data: { perspectives: edge.perspectives } })), name);
	let anyFaded = false;
	const nodes = payload.nodes.map((node) => {
		if (node.data.kind === "boundary") return node;
		const shown = node.data.perspectives?.find((p) => p.name === name);
		if (!shown) {
			anyFaded = true;
			return {
				...node,
				data: {
					...node.data,
					opacity: FADED_OPACITY
				}
			};
		}
		return {
			...node,
			data: {
				...node.data,
				...shown.background ? { background: shown.background } : {},
				...shown.textColor ? { textColor: shown.textColor } : {},
				...shown.stroke ? { stroke: shown.stroke } : {},
				perspectiveBadge: shown.value || name
			}
		};
	});
	const edges = payload.edges.map((edge) => {
		const shown = edge.perspectives?.find((p) => p.name === name);
		if (!shown) {
			anyFaded = true;
			return {
				...edge,
				opacity: FADED_OPACITY,
				dimmed: true
			};
		}
		return {
			...edge,
			...shown.color ? { color: shown.color } : {},
			perspectiveBadge: shown.value || name
		};
	});
	return {
		...payload,
		nodes: anyFaded ? nodes.map((node) => node.data.kind === "boundary" ? {
			...node,
			data: {
				...node.data,
				opacity: FADED_OPACITY
			}
		} : node) : nodes,
		edges,
		legend: entries
	};
}
/**
* A payload with what the view's `c4studio.highlight` leaves out faded
* (PP-413), as a perspective fades it. The server says what that is, and
* adds the key's row; a perspective shown instead has its own idea of both.
*/
function applyHighlight(payload) {
	return {
		...payload,
		nodes: payload.nodes.map((node) => node.data.muted ? {
			...node,
			data: {
				...node.data,
				opacity: FADED_OPACITY
			}
		} : node),
		edges: payload.edges.map((edge) => edge.muted ? {
			...edge,
			opacity: FADED_OPACITY,
			dimmed: true
		} : edge)
	};
}
// src/arrowheads.ts
var ARROWHEADS = [
	"filled",
	"open",
	"hollow",
	"none"
];
var asArrowhead = (value) => ARROWHEADS.find((kind) => kind === value);
var SIZE = 12;
var HALF = SIZE / 2;
/** The strokes of an open or hollow head: as heavy as the line, within
what still reads as a head. */
var headStroke = (width) => Math.min(Math.max(width, 1.5), 3);
/** One marker per kind, colour and weight, so heads match their lines. */
var arrowheadId = (kind, colour, width) => `arrow-${kind}-${colour.replace(/[^A-Za-z0-9]/g, "")}-${String(round(headStroke(width))).replace(".", "_")}`;
/** The `<marker>` for a head, or null for a line with none. Its tip is on
the box, whatever the line's weight. */
function arrowheadMarker(kind, colour, width) {
	if (kind === "none") return null;
	const [shape, tip] = headShape(kind, colour, headStroke(width));
	return {
		tag: "marker",
		attrs: {
			id: arrowheadId(kind, colour, width),
			viewBox: `0 0 16 ${SIZE}`,
			refX: tip,
			refY: HALF,
			markerWidth: 16,
			markerHeight: SIZE,
			markerUnits: "userSpaceOnUse",
			orient: "auto-start-reverse"
		},
		children: [shape]
	};
}
/** The head pointing right in a 12px-high box, and where its tip is. */
function headShape(kind, colour, stroke) {
	if (kind === "filled") return [prim("path", {
		d: "M 1 1 L 11 6 L 1 11 z",
		fill: colour
	}), 10];
	const line = {
		stroke: colour,
		strokeWidth: stroke,
		strokeLinejoin: "round"
	};
	return kind === "open" ? [prim("path", {
		d: "M 3 2 L 11 6 L 3 10",
		fill: "none",
		strokeLinecap: "round",
		...line
	}), 11 + stroke / 2] : [prim("path", {
		d: "M 2 1.5 L 11 6 L 2 10.5 z",
		fill: "#ffffff",
		...line,
		strokeWidth: 1.5
	}), 11.75];
}
/** The head at the end of a legend row's line, at `x`,`y`: the row is 18
by 12, its line on y + 6. */
function legendHeadPrims(kind, colour, x, y) {
	if (kind === "none") return [];
	const [shape] = headShape(kind, colour, 1.5);
	return [group({ transform: `translate(${round(x + 7.6)} ${round(y + 1.2)}) scale(0.8)` }, [shape])];
}
// src/lineMarks.ts
var RING = 1.5;
/** From the end of the line to the middle of the dot: clear of the head. */
var FROM_END = 20;
/** Everything drawn on the line, over it. */
function lineMarkPrims(marks, path, colour, label) {
	if (!marks?.initiator && !marks?.ref) return [];
	const points = flatten(path);
	const number = marks.ref ? (({ x, y }) => refDisc(marks.ref, x, y, REF_RADIUS, colour))(refPoint(points, marks.initiator === "source", label)) : [];
	return [...initiatorDot(marks, points, colour), ...number];
}
var REF_RADIUS = 9;
/** From the ends of the line to the middle of a number: clear of the box
and of the head, and of a dot at the source. */
var REF_FROM_SOURCE = 24;
var REF_PAST_DOT = 38;
var REF_FROM_TARGET = 28;
/** Where the line's label is drawn, if it has one. */
function labelBox(data, at) {
	if (!hasLabel(data)) return void 0;
	const { width, height } = edgeLabelLayout(data);
	return {
		x: at.labelX + (data.labelOffset?.[0] ?? 0) - width / 2,
		y: at.labelY + (data.labelOffset?.[1] ?? 0) - height / 2,
		width,
		height
	};
}
/** The first place from the source where the number is on nothing else. */
function refPoint(points, dotted, label) {
	const length = lengthOf(points);
	const first = dotted ? REF_PAST_DOT : REF_FROM_SOURCE;
	const room = 11;
	for (let along = first; along <= length - REF_FROM_TARGET; along += 4) {
		const at = pointAt(points, along);
		if (!(label && at.x > label.x - room && at.x < label.x + label.width + room && at.y > label.y - room && at.y < label.y + label.height + room)) return at;
	}
	return pointAt(points, Math.min(first, length / 2));
}
function initiatorDot(marks, points, colour) {
	if (!marks.initiator) return [];
	const length = lengthOf(points);
	const inset = Math.min(FROM_END, length / 2);
	const at = pointAt(points, marks.initiator === "source" ? inset : length - inset);
	return [{
		...prim("circle", {
			className: "c4-initiator",
			cx: at.x,
			cy: at.y,
			r: 5.25,
			fill: colour,
			stroke: "#ffffff",
			strokeWidth: RING
		}),
		children: [prim("title", {}, "Starts the exchange")]
	}];
}
// src/legendCue.ts
var PLAIN_STROKE = "#8590a2";
/** As heavy as a line can be in a 14px box and still leave a box. */
var MAX_STROKE = 3;
/** Whether the row is drawn here; a boundary's has its own swatch. */
var isCue = (entry) => Boolean(entry.cue) && entry.shape !== "Boundary";
function cueSwatchPrims(entry, x, y, size) {
	const glyph = entry.notation?.glyph;
	if (glyph) return (glyph.state ? stateGlyph : changeGlyph)(glyph, x + size / 2, y + size / 2);
	const width = Math.min(entry.strokeWidth ?? 1, MAX_STROKE);
	const box = {
		x: x + width / 2,
		y: y + width / 2,
		width: size - width,
		height: size - width
	};
	const strength = entry.notation?.fillOpacity;
	const paint = {
		fill: entry.colour ?? "#ffffff",
		fillOpacity: strength === void 0 || strength === 1 ? void 0 : strength,
		stroke: entry.stroke ?? PLAIN_STROKE,
		strokeWidth: width,
		...swatchDash(entry.border, width),
		opacity: entry.opacity === void 0 ? void 0 : entry.opacity / 100
	};
	const outline = shapeOf(entry.shape, box, size).map(([tag, attrs]) => prim(tag, {
		...attrs,
		...paint,
		fill: attrs.fill ?? paint.fill
	}));
	const prims = isHatched(entry) ? hatched(outline, paint.fill) : outline;
	return entry.textColour && !entry.colour && !entry.stroke && !entry.shape && !entry.border ? [...prims, textPrim("a", x + size / 2, y + size / 2 + 3, 10, entry.textColour, {
		fontWeight: 600,
		textAnchor: "middle"
	})] : prims;
}
function shapeOf(shape, { x, y, width, height }, size) {
	const own = outlineOf(shape);
	if (own) {
		const tall = height * own.swatch;
		const box = {
			x,
			y: y + (height - tall) / 2,
			width,
			height: tall
		};
		const scale = own.swatchScale ?? size / 70;
		const lines = own.lines?.(box, scale);
		return [["path", { d: own.path(box, scale) }], ...lines ? [["path", {
			d: lines,
			fill: "none"
		}]] : []];
	}
	const [cx, cy] = [x + width / 2, y + height / 2];
	switch (shape) {
		case "Person":
		case "Robot": return [["circle", {
			cx,
			cy: y + 3.5,
			r: 3.5
		}], ["rect", {
			x,
			y: y + 6,
			width,
			height: height - 6,
			rx: 3
		}]];
		case "Cylinder":
		case "Bucket":
		case "Pipe": return [["rect", {
			x,
			y: y + 3,
			width,
			height: height - 3
		}], ["ellipse", {
			cx,
			cy: y + 3,
			rx: width / 2,
			ry: 3
		}]];
		case "Circle":
		case "Ellipse": return [["circle", {
			cx,
			cy,
			r: width / 2
		}]];
		case "Hexagon": return [["path", { d: `M ${x + 3} ${y} H ${x + width - 3} L ${x + width} ${cy} L ${x + width - 3} ${y + height} H ${x + 3} L ${x} ${cy} Z` }]];
		case "Box": return [["rect", {
			x,
			y,
			width,
			height
		}]];
		default: return [["rect", {
			x,
			y,
			width,
			height,
			rx: 3
		}]];
	}
}
// src/tags.ts
var OUTLINE = "#5b6474";
var INK = "#3f4856";
/** `text`, cut to `room` with an ellipsis. */
function fitted(text, room) {
	if (measureText(text, 9.5) <= room) return text;
	let kept = text;
	while (kept && measureText(`${kept}…`, 9.5) > room) kept = kept.slice(0, -1);
	return `${kept.trimEnd()}…`;
}
/** One row's pills, centred on `cx` with their top at `top`. */
function rowPrims(tags, cx, top, room) {
	const each = (room - 4 * (tags.length - 1)) / tags.length - 12;
	const pills = (tags.reduce((sum, t) => sum + measureText(t, 9.5) + 12 + 4, -4) <= room ? tags : tags.map((t) => fitted(t, each))).map((text) => ({
		text,
		width: measureText(text, TAG_SIZE) + 12
	}));
	let at = cx - pills.reduce((sum, { width }) => sum + width + 4, -4) / 2;
	return pills.flatMap(({ text, width }) => {
		const left = at;
		at += width + 4;
		return [prim("rect", {
			x: left + .5,
			y: top + .5,
			width: width - 1,
			height: 13,
			rx: 6.5,
			fill: "#ffffff",
			stroke: OUTLINE,
			strokeWidth: 1
		}), textPrim(text, left + width / 2, top + 7 + TAG_SIZE * .36, TAG_SIZE, INK, { textAnchor: "middle" })];
	});
}
/** The tags, centred on `cx` with their top at `top`, no wider than `room`. */
function tagPrims(tags, cx, top, room) {
	if (!tags?.length) return [];
	return [group({ className: "c4-tags" }, [prim("title", {}, tags.join(", ")), ...tagRows(tags, room).flatMap((row, index) => rowPrims(row, cx, top + index * 18, room))])];
}
// src/svg.ts
var FALLBACK_FILL = "#78909c";
var TEXT_COLOUR = "#ffffff";
var TITLE_SIZE = 18;
var TITLE_COLOUR = "#172b4d";
var TITLE_GAP = 20;
var LEGEND_SWATCH = 14;
var LEGEND_LABEL_SIZE = 11;
var LEGEND_LABEL_COLOUR = "#44546f";
var LEGEND_MAX_ROWS = 6;
var BADGE_SIZE = 10;
var BADGE_HEIGHT = 16;
var LEGEND_PAD_Y = 10;
var LEGEND_PAD_X = 12;
var LEGEND_BORDER = 1;
var LEGEND_ROW_GAP = 6;
var LEGEND_COLUMN_GAP = 22;
var LEGEND_SWATCH_GAP = 8;
var LEGEND_LABEL_MAX_WIDTH = 200;
var LEGEND_LEADING = 13;
/** `.legend__swatch--line`, the miniature relationship. */
var LEGEND_LINE_SWATCH = {
	width: 18,
	height: 12
};
var NOTE_LINE_WIDTH = 420;
var NOTE_GAP = 6;
var NOTE_RULE_GAP = 8;
var NOTE_MARKER_GAP = 6;
var ARROW = 10;
var EDGE_LABEL_COLOUR = "#6b7684";
var EDGE_LABEL_BG = "rgba(255,255,255,0.92)";
var EDGE_LABEL_BORDER = "#e2e5ea";
/** The edge label's perspective pill: `--accent` on `--accent-soft`. */
var EDGE_BADGE_COLOUR = "#1976d2";
var EDGE_BADGE_BG = "#e8f1fb";
/** `.edge-label__perspective`: margin-left 6px, padding 0 5px. */
var EDGE_BADGE_GAP = 6;
/** `.edge-label--future`: a dimmed edge's label, faded less than its line. */
var DIMMED_LABEL_OPACITY = .15;
/**
* The title row from its top-left corner: the logo, then the text centred
* on it, as `.diagram-title` lays them out with flexbox in the Studio.
*/
function paintTitle(title, logo, x, y) {
	if (!logo) return textLine(title, x, y + TITLE_SIZE, TITLE_SIZE, TITLE_COLOUR, 1, 600, "start");
	const width = logoWidth(logo);
	const baseline = y + Math.max(TITLE_SIZE, 28) / 2 + TITLE_SIZE * .35;
	return `<image x="${round(x)}" y="${round(y + 0)}" width="${round(width)}" height="28" preserveAspectRatio="xMidYMid meet" href="${escapeXml(logo.src)}"/>` + textLine(title, x + width + 10, baseline, TITLE_SIZE, TITLE_COLOUR, 1, 600, "start");
}
/**
* Mark a drawn thing for a script to find (PP-313): `c4 publish` makes a
* diagram interactive by looking boxes and lines up by these attributes.
* Attributes only; nothing drawn changes, and a viewer with no script
* ignores them.
*/
function hooked(className, attributes, markup) {
	return `<g class="${className}"${Object.entries(attributes).filter(([, value]) => value !== void 0 && value !== "").map(([name, value]) => ` data-c4-${name}="${escapeXml(String(value))}"`).join("")}>${markup}</g>`;
}
/** Wrap `markup` in a link when the node has one (PP-304). */
function linked(href, label, markup) {
	if (!href) return markup;
	return `<a href="${escapeXml(href)}" class="c4-link"><title>${escapeXml(label)}</title>${markup}</a>`;
}
function textLine(content, x, y, size, colour, opacity = 1, weight = 400, anchor = "middle") {
	const fill = opacity === 1 ? colour : `${colour}" opacity="${opacity}`;
	return `<text x="${round(x)}" y="${round(y)}" font-family="${FONT}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" fill="${fill}">${escapeXml(content)}</text>`;
}
/** Absolute positions: React Flow nests children inside their parent. */
function place(nodes) {
	const byId = new Map(nodes.map((n) => [n.id, n]));
	const placed = /* @__PURE__ */ new Map();
	const absolute = (node) => {
		let x = node.position.x;
		let y = node.position.y;
		let parent = node.parentNode ? byId.get(node.parentNode) : void 0;
		while (parent) {
			x += parent.position.x;
			y += parent.position.y;
			parent = parent.parentNode ? byId.get(parent.parentNode) : void 0;
		}
		return {
			x,
			y
		};
	};
	for (const node of nodes) {
		const { x, y } = absolute(node);
		const data = node.data ?? {};
		const isBoundary = node.type === "boundary";
		const isPerson = !isBoundary && isPersonNode(data);
		const width = Number(node.style?.width ?? (isBoundary ? 200 : nodeWidth(data)));
		const drawn = isBoundary || node.style?.height ? void 0 : nodeDrawnBox(data, width);
		placed.set(node.id, {
			id: node.id,
			parent: node.parentNode,
			x,
			y,
			width,
			height: Number(node.style?.height ?? drawn?.height ?? 0),
			isBoundary,
			isPerson,
			...drawn ? { textTop: drawn.bodyTop + drawn.textTop } : {},
			data
		});
	}
	return placed;
}
function fillOf(data) {
	return data.background || data.color || FALLBACK_FILL;
}
/**
* Where a line's baseline sits below the middle of its line box, per pixel
* of font size: the font's ascent less half its height, as CSS centres the
* glyphs in the box. SF Pro's ascent is 0.952em and descent 0.241em.
*/
var LINE_BOX_BASELINE = .952 - .5965;
function paintNode(node) {
	const fill = fillOf(node.data);
	const below = textBelow(node.data);
	const sized = shapeSize(node.data) !== void 0;
	const colour = below ? inkOnCanvas(node.data.textColor) : node.data.textColor || TEXT_COLOUR;
	const secondary = node.data.notation?.secondaryColor;
	const chosen = below && secondary ? inkOnCanvas(secondary) : secondary;
	const second = chosen ?? colour;
	const faint = (opacity) => chosen ? 1 : opacity;
	const parts = [];
	const body = {
		...node,
		...shapeBox(node.data, node)
	};
	parts.push(toMarkup(nodeShapePrims(node.data, body, fill)));
	const innerWidth = textWidth(node.data, node.width);
	const beside = iconRoom(node.data);
	const centreX = node.x + (node.width + beside) / 2;
	const type = nodeTypography(node.data);
	const { label: labelLines, meta: metaLines, description: descriptionLines } = nodeTextLines(node.data, innerWidth);
	const tags = node.data.marks?.tags;
	const tagsTall = tagsHeight(tags, innerWidth);
	const paintTags = (top) => parts.push(toMarkup(tagPrims(tags, centreX, top, innerWidth)));
	const paintName = (line, baseline) => {
		if (!(node.data.marks?.proposed && line === labelLines[labelLines.length - 1])) {
			parts.push(textLine(line, centreX, baseline, type.label, colour, 1, 600));
			return;
		}
		const end = centreX + (measureText(line, type.label, true) - 6 - 7) / 2;
		parts.push(textLine(line, end, baseline, type.label, colour, 1, 600, "end"));
		parts.push(toMarkup([ringPrim(end + 6, baseline - type.label * .35, colour)]));
	};
	const padTop = node.isPerson ? 20 : 10;
	let cursor = node.textTop !== void 0 ? node.y + node.textTop - 1 : body.y + padTop;
	if (below) cursor = body.y + body.height + 6 - 1;
	else if (sized) cursor = body.y + (body.height - textHeight(node.data, innerWidth)) / 2 - 1;
	else if (beside && node.textTop === void 0) {
		const { border, padTop: over, padBottom } = nodeInsets(node.data);
		const room = body.height - 2 * border - over - padBottom;
		cursor = body.y + border + over + Math.max(0, (room - textHeight(node.data, innerWidth)) / 2) - 1;
	} else if (node.data.fontSize) {
		const text = (node.data.icon?.startsWith("data:") && !beside ? 36 : 0) + labelLines.length * type.labelLeading + (metaLines.length ? type.metaGap + metaLines.length * type.metaLeading : 0) + (descriptionLines.length ? type.descriptionGap + descriptionLines.length * type.descriptionLeading : 0) + (tags ? 4 + tagsTall : 0) + (node.data.marks?.labelId ? 12 : 0);
		cursor = body.y + Math.max(padTop, (body.height - text) / 2);
	}
	const icon = node.data.icon;
	if (icon && icon.startsWith("data:")) {
		const tint = node.data.iconTint ? ` filter="url(#${tintFilterId(node.data.iconTint)})"` : "";
		const size = below ? underIcon(body) : 30;
		const position = below ? "Inside" : node.data.iconPosition;
		const { padTop: over, padBottom } = nodeInsets(node.data);
		const left = position === "Left" ? centreX - innerWidth / 2 - beside : centreX - size / 2;
		const top = position === "Inside" ? body.y + (body.height - size) / 2 : position === "Left" ? body.y + (body.height + over - padBottom - size) / 2 : position === "Bottom" ? cursor + textHeight(node.data, innerWidth) - 2 - size : cursor + 2;
		parts.push(`<image x="${round(left)}" y="${round(top)}" width="${round(size)}" height="${round(size)}" preserveAspectRatio="xMidYMid meet" href="${escapeXml(icon)}"${tint}/>`);
		if (!position || position === "Top") cursor += 36;
	}
	const { labelId } = node.data.marks ?? {};
	if (labelId) {
		const id = fitMono(labelId, 9, innerWidth - 2 * labelInset(node.data));
		parts.push(toMarkup([textPrim(id, centreX, cursor + 9, 9, second, {
			fontFamily: MONO,
			textAnchor: "middle",
			fillOpacity: chosen ? void 0 : .85
		})]));
		cursor += 12;
	}
	if (type !== DEFAULT_TYPOGRAPHY) {
		const fields = [
			[
				labelLines,
				type.label,
				type.labelLeading,
				0,
				1,
				600
			],
			[
				metaLines,
				type.meta,
				type.metaLeading,
				type.metaGap,
				faint(.85),
				400
			],
			[
				descriptionLines,
				type.description,
				type.descriptionLeading,
				type.descriptionGap,
				faint(.8),
				400
			]
		];
		for (const [lines, size, leading, gap, opacity, weight] of fields) {
			if (lines === descriptionLines && tags) {
				paintTags(cursor + 4);
				cursor += 4 + tagsTall;
			}
			if (!lines.length) continue;
			cursor += gap;
			for (const line of lines) {
				const baseline = cursor + leading / 2 + LINE_BOX_BASELINE * size;
				if (lines === labelLines) paintName(line, baseline);
				else parts.push(textLine(line, centreX, baseline, size, second, opacity, weight));
				cursor += leading;
			}
		}
	} else {
		cursor += type.label;
		for (const line of labelLines) {
			paintName(line, cursor);
			cursor += type.labelLeading;
		}
		if (metaLines.length) {
			cursor += type.metaGap;
			for (const line of metaLines) {
				parts.push(textLine(line, centreX, cursor, type.meta, second, faint(.85)));
				cursor += type.metaLeading;
			}
		}
		if (tags) {
			const leading = metaLines.length ? type.metaLeading : type.labelLeading;
			paintTags(cursor - leading + 2 + 4);
			cursor += 4 + tagsTall;
		}
		if (descriptionLines.length) {
			cursor += type.descriptionGap - type.descriptionLeading + type.description;
			for (const line of descriptionLines) {
				parts.push(textLine(line, centreX, cursor, type.description, second, faint(.8)));
				cursor += type.descriptionLeading;
			}
		}
	}
	const badge = node.data.perspectiveBadge;
	if (badge) {
		const badgeWidth = measureText(badge, BADGE_SIZE) + 10;
		const badgeX = node.x + perspectiveInset(node.data, body);
		const badgeY = node.y - BADGE_HEIGHT / 2;
		parts.push(`<rect x="${round(badgeX)}" y="${round(badgeY)}" width="${round(badgeWidth)}" height="${BADGE_HEIGHT}" rx="7" ry="7" fill="${EDGE_LABEL_BG}" stroke="${EDGE_LABEL_BORDER}"/>` + textLine(badge, badgeX + badgeWidth / 2, badgeY + BADGE_HEIGHT - 4, BADGE_SIZE, EDGE_LABEL_COLOUR, 1, 600));
	}
	parts.push(toMarkup(markPrims(node.data, body, badge ? measureText(badge, BADGE_SIZE) + 10 + perspectiveInset(node.data, body) : 0)));
	const opacity = node.data.opacity;
	const markup = opacity !== void 0 && opacity < 100 ? `<g opacity="${round(Math.max(0, opacity) / 100)}">${parts.join("")}</g>` : parts.join("");
	return hooked("c4-node", { id: node.id }, linked(node.data.href, node.data.label ?? "", markup));
}
function faded({ data }, markup) {
	const { opacity } = data;
	return opacity !== void 0 && opacity < 100 ? `<g opacity="${round(Math.max(0, opacity) / 100)}">${markup}</g>` : markup;
}
/** A boundary, without its title when that is `raised` over the lines. */
function paintBoundary(node, raised) {
	const markup = toMarkup(boundaryPrims(node.data, node)) + (raised ? "" : linked(node.data.href, node.data.label ?? "", toMarkup(boundaryLabelPrims(node.data, node)))) + toMarkup(boundaryMarkPrims(node.data, node));
	return hooked("c4-boundary", { id: node.id }, faded(node, markup));
}
/** The title of a boundary a line runs through, for over the lines. */
function paintRaisedTitle(node, placed) {
	const chain = [];
	for (let at = node; at; at = at.parent ? placed.get(at.parent) : void 0) chain.unshift(at.data);
	const plate = toMarkup(titlePlatePrims(node.data, node, titleBackground(chain)));
	const words = toMarkup(boundaryLabelPrims(node.data, node));
	return hooked("c4-boundary-title", { id: node.id }, faded(node, plate + linked(node.data.href, node.data.label ?? "", words)));
}
/** One tint filter per icon colour (PP-234). */
function tintFilterId(colour) {
	return `tint-${colour.replace(/[^A-Za-z0-9]/g, "")}`;
}
/**
* Flood the icon's own alpha with the tint: the Studio's CSS mask in SVG
* 1.1 terms, which every SVG viewer draws, where `mask-type="alpha"` is
* SVG 2 and not.
*/
function tintFilterDefs(nodes) {
	const colours = /* @__PURE__ */ new Set();
	for (const node of nodes) if (node.data.iconTint && node.data.icon?.startsWith("data:")) colours.add(node.data.iconTint);
	return [...colours].map((colour) => `<filter id="${tintFilterId(colour)}" color-interpolation-filters="sRGB"><feFlood flood-color="${escapeXml(colour)}"/><feComposite in2="SourceAlpha" operator="in"/></filter>`).join("");
}
/** The hatch pattern, once, when anything uses it. */
var hatchDefs = ({ nodes, legend }) => [...nodes.map((n) => n.data), ...legend ?? []].some(isHatched) ? toMarkup([hatchPattern()]) : "";
/** One arrowhead marker per line colour, so heads match their lines. */
function arrowMarkerId(colour) {
	return `arrow-${colour.replace(/[^A-Za-z0-9]/g, "")}`;
}
function arrowMarkerDefs(edges) {
	const colours = /* @__PURE__ */ new Set([EDGE_COLOUR]);
	const chosen = /* @__PURE__ */ new Map();
	for (const edge of edges) {
		const kind = asArrowhead(edge.notation?.arrowhead);
		if (kind) {
			const marker = arrowheadMarker(kind, edge.color || "#707070", edge.thickness ?? 2);
			if (marker) chosen.set(String(marker.attrs.id), toMarkup([marker]));
		} else if (edge.color) colours.add(edge.color);
	}
	return [...colours].map((colour) => `<marker id="${arrowMarkerId(colour)}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="${ARROW}" markerHeight="${ARROW}" markerUnits="userSpaceOnUse" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="${colour}"/></marker>`).join("") + [...chosen.values()].join("");
}
function paintEdge(edge, placed, lineStyle, curveOffset) {
	const source = placed.get(edge.source);
	const target = placed.get(edge.target);
	if (!source || !target) return {
		line: "",
		label: "",
		path: "",
		extent: []
	};
	const end = (node) => node.isBoundary ? endRect(node, node.data.notation?.shape) : nodeEnd(node, node.data);
	const geometry = edgeGeometry({
		source: end(source),
		target: end(target),
		lineStyle,
		waypoints: edge.waypoints,
		curveOffset,
		routing: edge.routing,
		styleRouting: edge.styleRouting,
		sides: edge.sides
	});
	const d = roundPath(geometry.path);
	const colour = edge.color || "#707070";
	const strokeWidth = edge.thickness ?? 2;
	const dash = dashMarkup(dashPaint(asEdgeLineStyle(edge.lineStyle), strokeWidth));
	const opacity = edge.opacity !== void 0 ? ` opacity="${edge.opacity / 100}"` : "";
	const kind = asArrowhead(edge.notation?.arrowhead);
	const marker = kind ? arrowheadId(kind, colour, strokeWidth) : arrowMarkerId(colour);
	const path = hooked("c4-edge", {
		id: edge.id,
		source: edge.source,
		target: edge.target,
		order: edge.order
	}, `<path d="${d}" fill="none" stroke="${colour}" stroke-width="${strokeWidth}"${dash}${opacity}` + (kind === "none" ? "/>" : ` marker-end="url(#${marker})"/>`) + toMarkup(lineMarkPrims(edge.marks, geometry.path, colour, labelBox(edge, geometry))));
	const reach = ARROW / 2 + strokeWidth;
	const extent = pathPoints(geometry.path).map(([x, y]) => ({
		x: x - reach,
		y: y - reach,
		width: 2 * reach,
		height: 2 * reach
	}));
	if (!hasLabel(edge)) return {
		line: path,
		label: "",
		path: geometry.path,
		extent
	};
	const cx = geometry.labelX + (edge.labelOffset?.[0] ?? 0);
	const cy = geometry.labelY + (edge.labelOffset?.[1] ?? 0);
	const box = edgeLabelLayout(edge);
	const { lines, height } = box;
	const { size, leading } = box.type;
	const badge = edge.perspectiveBadge;
	const badgeWidth = badge ? measureText(badge, size, true) + 10 : 0;
	const last = lines.length - 1;
	const ink = labelColour(edge, colour) ?? EDGE_LABEL_COLOUR;
	const rows = lines.map((line, i) => {
		const text = measureText(line, size);
		const after = i === 0 ? box.after : 0;
		const pill = badge && i === last ? EDGE_BADGE_GAP + badgeWidth : 0;
		return {
			line,
			text,
			after,
			pill,
			width: text + after + pill
		};
	});
	const width = Math.max(box.width, ...rows.map((row) => row.width + 12));
	const top = cy - height / 2;
	const middle = (i) => top + 2 + leading * i + leading / 2;
	const baseline = (i) => middle(i) + .35 * size;
	const label = (box.bare && !badge ? "" : `<rect x="${round(cx - width / 2)}" y="${round(top)}" width="${round(width)}" height="${round(height)}" rx="4" ry="4" fill="${EDGE_LABEL_BG}" stroke="${EDGE_LABEL_BORDER}"/>`) + rows.map((row, i) => {
		if (!row.after && !row.pill) return textLine(row.line, cx, baseline(i), size, ink);
		const left = cx - row.width / 2;
		return row.line ? textLine(row.line, left, baseline(i), size, ink, 1, 400, "start") : "";
	}).join("") + toMarkup(box.afterPrims(cx - rows[0].width / 2 + rows[0].text, middle(0))) + (badge ? (() => {
		const row = rows[last];
		const x = cx - row.width / 2 + row.text + row.after + EDGE_BADGE_GAP;
		return `<rect x="${round(x)}" y="${round(top + 2 + leading * last)}" width="${round(badgeWidth)}" height="${leading}" rx="6" ry="6" fill="${EDGE_BADGE_BG}"/>` + textLine(badge, x + badgeWidth / 2, baseline(last), size, EDGE_BADGE_COLOUR, 1, 600);
	})() : "");
	extent.push({
		x: cx - width / 2,
		y: top,
		width,
		height
	});
	return {
		line: path,
		path: geometry.path,
		label: hooked("c4-edge-label", { id: edge.id }, edge.dimmed ? `<g opacity="${DIMMED_LABEL_OPACITY}">${label}</g>` : label),
		extent
	};
}
/** Every coordinate pair in path data, in order. Each command this file's
paths use (`M`, `L`, `C`, `Q`) takes only x, y pairs. */
function pathPoints(d) {
	const numbers = (d.match(/-?\d+(?:\.\d+)?(?:e-?\d+)?/g) ?? []).map(Number);
	const points = [];
	for (let i = 0; i + 1 < numbers.length; i += 2) points.push([numbers[i], numbers[i + 1]]);
	return points;
}
/** Path data with every number rounded, as the rest of this file writes. */
/** Path data with rounded numbers, in one spelling — `M 1 2 L 3 4` — so
what a style draws reads the same whichever builder made it. */
function roundPath(d) {
	return d.replace(/-?\d+(?:\.\d+)?(?:e-?\d+)?/g, (n) => String(round(Number(n)))).replace(/,/g, " ").replace(/\s*([MLCQ])\s*/g, " $1 ").trim();
}
/** Widest line a 14px swatch can show and still read as a line. */
var LEGEND_LINE_MAX_WIDTH = 3;
/**
* A miniature relationship: the line as styled, with an arrowhead.
*
* Drawn as an explicit triangle rather than through `marker-end`, so the
* row does not depend on a marker def existing for this colour.
*/
function legendLineSwatch(entry, x, y) {
	const colour = entry.colour || "#707070";
	const width = Math.min(entry.thickness ?? 2, LEGEND_LINE_MAX_WIDTH);
	const dash = dashMarkup(swatchDash(asEdgeLineStyle(entry.lineStyle), width));
	const kind = asArrowhead(entry.notation?.arrowhead);
	if (kind) return `<path d="M${round(x)} ${round(y + 6)} H${round(x + (kind === "none" ? 18 : 14))}" fill="none" stroke="${colour}" stroke-width="${width}"${dash}/>` + toMarkup(legendHeadPrims(kind, colour, x, y));
	return `<path d="M${round(x)} ${round(y + 6)} H${round(x + 11)}" fill="none" stroke="${colour}" stroke-width="${width}"${dash}/><path d="M${round(x + 10)} ${round(y + 2.5)} L${round(x + 17)} ${round(y + 6)} L${round(x + 10)} ${round(y + 9.5)} Z" fill="${colour}"/>`;
}
/** A miniature of the node shape, so the swatch reads as what it explains. */
function legendSwatch(entry, x, y) {
	if (isCue(entry)) return toMarkup(cueSwatchPrims(entry, x, y, LEGEND_SWATCH));
	if (entry.kind === "relationship" && entry.opacity !== void 0) return `<g opacity="${entry.opacity / 100}">${legendLineSwatch(entry, x, y)}</g>`;
	const swatch = plainSwatch(entry, x, y);
	return isHatched(entry) && entry.shape !== "Boundary" && !outlineOf(entry.shape) ? swatch + plainSwatch({
		...entry,
		colour: HATCH_FILL
	}, x, y) : swatch;
}
function plainSwatch(entry, x, y) {
	if (entry.kind === "relationship") return legendLineSwatch(entry, x, y);
	const size = LEGEND_SWATCH;
	const half = size / 2;
	const fill = entry.colour || FALLBACK_FILL;
	const stroke = entry.border === "Dashed" || entry.border === "Dotted" ? ` stroke="${LEGEND_LABEL_COLOUR}" stroke-width="1.25"` + dashMarkup(swatchDash(entry.border, 1.25)) : ` stroke="${NODE_STROKE}" stroke-width="1"`;
	switch (entry.shape) {
		case "Boundary": return toMarkup(boundarySwatchPrims(entry, x, y, size));
		case "Person":
		case "Robot": return `<circle cx="${round(x + half)}" cy="${round(y + 4)}" r="3.5" fill="${fill}"${stroke}/><rect x="${round(x)}" y="${round(y + 6)}" width="${size}" height="8" rx="3" fill="${fill}"${stroke}/>`;
		case "Cylinder":
		case "Bucket":
		case "Pipe": return `<rect x="${round(x)}" y="${round(y + 3)}" width="${size}" height="8" fill="${fill}"${stroke}/><ellipse cx="${round(x + half)}" cy="${round(y + 3)}" rx="${half}" ry="3" fill="${fill}"${stroke}/>`;
		case "Circle":
		case "Ellipse": return `<circle cx="${round(x + half)}" cy="${round(y + half)}" r="${half}" fill="${fill}"${stroke}/>`;
		case "Hexagon": return `<polygon points="${[
			[x + 3, y],
			[x + size - 3, y],
			[x + size, y + half],
			[x + size - 3, y + size],
			[x + 3, y + size],
			[x, y + half]
		].map(([px, py]) => `${round(px)},${round(py)}`).join(" ")}" fill="${fill}"${stroke}/>`;
		case "Box": return `<rect x="${round(x)}" y="${round(y)}" width="${size}" height="${size}" fill="${fill}"${stroke}/>`;
		default:
			if (outlineOf(entry.shape)) return toMarkup(shapeSwatchPrims(entry, x, y, size));
			return `<rect x="${round(x)}" y="${round(y)}" width="${size}" height="${size}" rx="3" fill="${fill}"${stroke}/>`;
	}
}
/** A row's swatches: more than one when rules share its words (PP-406). */
var swatchesOf = (entry) => [entry, ...entry.also ?? []];
/** `.legend__swatches`'s gap between them. */
var SWATCHES_GAP = 4;
var swatchSize = (entry) => entry.kind === "relationship" ? LEGEND_LINE_SWATCH : {
	width: LEGEND_SWATCH,
	height: LEGEND_SWATCH
};
function swatchesSize(entry) {
	const sizes = swatchesOf(entry).map(swatchSize);
	return {
		width: sizes.reduce((sum, { width }) => sum + width, SWATCHES_GAP * (sizes.length - 1)),
		height: Math.max(...sizes.map(({ height }) => height))
	};
}
/**
* The legend's size and grid, worked out as the browser lays out
* `.legend` (PP-264): `e2e/render-fidelity.spec.ts` holds it to the
* canvas. Columns fill down six rows at a time, so a themed deployment
* view with a dozen styles grows sideways rather than doubling the
* image's height.
*/
function legendLayout(entries, notes) {
	const labels = entries.map((entry) => wrap(entry.label, LEGEND_LABEL_MAX_WIDTH, LEGEND_LABEL_SIZE, Number.POSITIVE_INFINITY));
	const labelWidth = (lines) => lines.length > 1 ? LEGEND_LABEL_MAX_WIDTH : Math.min(LEGEND_LABEL_MAX_WIDTH, measureText(lines[0] ?? "", LEGEND_LABEL_SIZE));
	const columns = [];
	const rows = [];
	entries.forEach((entry, index) => {
		const column = Math.floor(index / LEGEND_MAX_ROWS);
		const row = index % LEGEND_MAX_ROWS;
		const cell = swatchesSize(entry);
		columns[column] = Math.max(columns[column] ?? 0, cell.width + LEGEND_SWATCH_GAP + labelWidth(labels[index]));
		rows[row] = Math.max(rows[row] ?? 0, cell.height, labels[index].length * LEGEND_LEADING);
	});
	const sum = (values, gap) => values.length ? values.reduce((a, b) => a + b, 0) + gap * (values.length - 1) : 0;
	const gridWidth = sum(columns, LEGEND_COLUMN_GAP);
	while (entries.length && rows.length < LEGEND_MAX_ROWS) rows.push(0);
	const gridHeight = sum(rows, LEGEND_ROW_GAP);
	const markerWidth = Math.max(0, ...notes.map((note) => markerWidthOf(note, LEGEND_LABEL_SIZE)));
	const noteLines = notes.map((note) => note.relationships.flatMap((relationship) => wrap(noteLine(relationship), NOTE_LINE_WIDTH, LEGEND_LABEL_SIZE, Number.POSITIVE_INFINITY)));
	const notesWidth = notes.length ? markerWidth + NOTE_MARKER_GAP + Math.max(...noteLines.flat().map((line) => measureText(line, LEGEND_LABEL_SIZE))) : 0;
	const notesHeight = notes.length ? sum(noteLines.map((lines) => lines.length * LEGEND_LEADING), NOTE_GAP) + (entries.length ? 17 : 0) : 0;
	return {
		width: Math.max(gridWidth, notesWidth) + 26,
		height: gridHeight + notesHeight + 22,
		labels,
		columns,
		rows,
		noteLines,
		markerWidth
	};
}
function paintLegend(entries, notes, x, y) {
	const { width, height, labels, columns, rows, noteLines, markerWidth } = legendLayout(entries, notes);
	const left = x + LEGEND_BORDER + LEGEND_PAD_X;
	const top = y + LEGEND_BORDER + LEGEND_PAD_Y;
	const parts = [`<rect x="${round(x + .5)}" y="${round(y + .5)}" width="${round(width - 1)}" height="${round(height - 1)}" rx="6" fill="#ffffff" stroke="${EDGE_LABEL_BORDER}"/>`];
	const offset = (values, index, gap) => values.slice(0, index).reduce((a, b) => a + b + gap, 0);
	const baseline = 10.410499999999999;
	entries.forEach((entry, index) => {
		const column = Math.floor(index / LEGEND_MAX_ROWS);
		const row = index % LEGEND_MAX_ROWS;
		const cellX = left + offset(columns, column, LEGEND_COLUMN_GAP);
		const cellY = top + offset(rows, row, LEGEND_ROW_GAP);
		const swatch = swatchesSize(entry);
		let swatchX = cellX;
		for (const shown of swatchesOf(entry)) {
			const { width: wide, height: tall } = swatchSize(shown);
			parts.push(legendSwatch(shown, swatchX, cellY + (rows[row] - tall) / 2));
			swatchX += wide + SWATCHES_GAP;
		}
		const textTop = cellY + (rows[row] - labels[index].length * LEGEND_LEADING) / 2;
		labels[index].forEach((line, lineIndex) => {
			parts.push(textLine(line, cellX + swatch.width + LEGEND_SWATCH_GAP, textTop + lineIndex * LEGEND_LEADING + baseline, LEGEND_LABEL_SIZE, LEGEND_LABEL_COLOUR, 1, 400, "start"));
		});
	});
	let noteY = top + (rows.length ? offset(rows, rows.length, LEGEND_ROW_GAP) - LEGEND_ROW_GAP : 0);
	if (notes.length && entries.length) {
		noteY += NOTE_RULE_GAP;
		parts.push(`<line x1="${round(left)}" y1="${round(noteY + .5)}" x2="${round(x + width - LEGEND_BORDER - LEGEND_PAD_X)}" y2="${round(noteY + .5)}" stroke="${EDGE_LABEL_BORDER}"/>`);
		noteY += 9;
	}
	notes.forEach((note, index) => {
		const textX = left + markerWidth + NOTE_MARKER_GAP;
		parts.push(note.reference ? toMarkup(keyDisc(note, left, noteY)) : textLine(noteMarker(note.marker), left, noteY + baseline, LEGEND_LABEL_SIZE, LEGEND_LABEL_COLOUR, 1, 600, "start"));
		noteLines[index].forEach((line, lineIndex) => {
			parts.push(textLine(line, textX, noteY + lineIndex * LEGEND_LEADING + baseline, LEGEND_LABEL_SIZE, LEGEND_LABEL_COLOUR, 1, 400, "start"));
		});
		noteY += noteLines[index].length * LEGEND_LEADING + NOTE_GAP;
	});
	return {
		markup: parts.join(""),
		width,
		height
	};
}
/** Build the React Flow nodes/edges the layout expects, as the SPA does. */
function toFlow(payload) {
	return {
		nodes: payload.nodes.map((n) => ({
			id: n.id,
			type: n.data.kind === "boundary" ? "boundary" : "element",
			position: n.position ?? {
				x: 0,
				y: 0
			},
			data: n.data,
			...n.parentId ? { parentNode: n.parentId } : {},
			...n.size ? { style: {
				width: n.size.width,
				height: n.size.height
			} } : {}
		})),
		edges: payload.edges.map((e) => ({
			id: e.id,
			source: e.source,
			target: e.target,
			data: {
				label: e.label,
				marks: e.marks,
				notation: e.notation,
				styleFontSize: e.styleFontSize,
				styleWidth: e.styleWidth
			}
		}))
	};
}
/**
* Render a view's graph payload as a standalone SVG document.
*
* Positions come from the stored layout when the payload carries one and
* from a fresh auto-layout otherwise — the same rule the SPA applies, via
* the same code.
*/
async function renderSvg(payload, options = {}) {
	const drawn = await drawView(payload, options);
	if (!drawn) return `<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0"/>`;
	return svgDocument(drawn.width, drawn.height, options.title ?? "", [drawn.payload], drawn.markup, options);
}
var PANEL_RULE = "#dfe3ea";
/**
* Several views side by side in one document, a heading over each
* (PP-385): the same drawing as `renderSvg`, so a panel is the view as it
* is drawn alone. Definitions are shared, each written once.
*/
async function renderPanels(panels, options = {}) {
	const drawn = [];
	for (const { title, payload } of panels) {
		const view = await drawView(payload, {
			...options,
			title
		});
		if (view) drawn.push(view);
	}
	let width = 0;
	const height = Math.max(0, ...drawn.map((view) => view.height));
	const parts = drawn.map((view, index) => {
		const x = width;
		width += view.width;
		return (index ? `<line x1="${x + .5}" y1="0" x2="${x + .5}" y2="${height}" stroke="${PANEL_RULE}"/>` : "") + `<g class="c4-panel" transform="translate(${x},0)">${view.markup}</g>`;
	});
	const title = options.title ?? panels.map((panel) => panel.title).join(" | ");
	return svgDocument(width, height, title, drawn.map((view) => view.payload), parts.join(""), options);
}
function svgDocument(width, height, title, payloads, markup, options) {
	const background = options.background === null ? "" : `<rect width="100%" height="100%" fill="${options.background ?? "#ffffff"}"/>`;
	const nodes = payloads.flatMap((payload) => payload.nodes);
	const edges = payloads.flatMap((payload) => payload.edges);
	const legend = payloads.flatMap((payload) => (payload.legend ?? []).flatMap(swatchesOf));
	return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" font-family="${FONT}">` + (title ? `<title>${escapeXml(title)}</title>` : "") + `<defs>${arrowMarkerDefs(edges)}${tintFilterDefs(nodes)}${hatchDefs({
		nodes,
		edges,
		legend
	})}</defs>` + background + markup + `</svg>\n`;
}
/** Lay out and paint one view, or null when it draws nothing. */
async function drawView(payload, options) {
	const padding = options.padding ?? 24;
	if (options.perspective) payload = applyPerspective(payload, options.perspective);
	else payload = applyHighlight(payload);
	const { nodes, edges } = toFlow(payload);
	let positioned;
	if (needsAutoLayout(payload.nodes)) {
		const laid = await layoutGraphWithRoutes(nodes, edges, payload.rankDirection ?? "TB", {
			rankSeparation: payload.rankSeparation,
			nodeSeparation: payload.nodeSeparation,
			engine: asLayoutEngine(payload.layoutEngine),
			loadElk: options.loadElk
		});
		positioned = laid.nodes;
		const routed = payload.edges.map((e) => withLayoutRoute(e, laid.routes.get(e.id)));
		payload = {
			...payload,
			edges: routed
		};
	} else positioned = await normalizeStoredPositions(nodes, edges);
	const placed = place(positioned);
	const boxes = [...placed.values()];
	if (boxes.length === 0) return null;
	const title = options.title ?? "";
	const drawTitle = title !== "" && options.showTitle !== false;
	const entries = payload.legend ?? [];
	const notes = payload.notes ?? [];
	const drawLegend = (entries.length > 0 || notes.length > 0) && options.showLegend !== false;
	const draggedTitle = drawTitle ? payload.chrome?.title : void 0;
	const placement = chromePlacement(positioned).legend;
	const legendAt = drawLegend ? payload.chrome?.legend ?? [placement.x, placement.y] : void 0;
	const legendSize = drawLegend ? legendLayout(entries, notes) : null;
	const logo = drawTitle && payload.workspaceIcon?.src.startsWith("data:") ? payload.workspaceIcon : void 0;
	const logoSpace = logo ? logoWidth(logo) + 10 : 0;
	const titleRow = logo ? Math.max(TITLE_SIZE, 28) : TITLE_SIZE;
	const titleWidth = logoSpace + measureText(title, TITLE_SIZE, true);
	let minX = Math.min(...boxes.map((b) => b.x));
	let minY = Math.min(...boxes.map((b) => b.y));
	let maxX = Math.max(...boxes.map((b) => b.x + b.width));
	let maxY = Math.max(...boxes.map((b) => b.y + b.height));
	const include = (x, y, w, h) => {
		minX = Math.min(minX, x);
		minY = Math.min(minY, y);
		maxX = Math.max(maxX, x + w);
		maxY = Math.max(maxY, y + h);
	};
	if (draggedTitle) include(draggedTitle[0], draggedTitle[1], titleWidth, titleRow);
	if (legendAt && legendSize) include(legendAt[0], legendAt[1], legendSize.width, legendSize.height);
	const lineStyle = asLineStyle(payload.lineStyle);
	const offsets = curveOffsets(payload.edges);
	const painted = payload.edges.map((edge) => paintEdge(edge, placed, lineStyle, offsets.get(edge.id)));
	for (const area of painted.flatMap((edge) => edge.extent)) include(area.x, area.y, area.width, area.height);
	const diagramWidth = maxX - minX;
	const diagramHeight = maxY - minY;
	const titleHeight = drawTitle && !draggedTitle ? titleRow + TITLE_GAP : 0;
	const width = Math.ceil(diagramWidth + 2 * padding);
	const height = Math.ceil(titleHeight + diagramHeight + 2 * padding);
	const shift = `translate(${round(padding - minX)},${round(padding + titleHeight - minY)})`;
	const boundaries = boxes.filter((b) => b.isBoundary);
	const leaves = boxes.filter((b) => !b.isBoundary);
	const crossed = boundaries.filter((b) => painted.some((edge) => crossesTitle(edge.path, b.data, b)));
	const body = [
		...boundaries.map((b) => paintBoundary(b, crossed.includes(b))),
		...painted.map((edge) => edge.line),
		...crossed.map((b) => paintRaisedTitle(b, placed)),
		...leaves.map(paintNode),
		...painted.map((edge) => edge.label),
		draggedTitle ? paintTitle(title, logo, draggedTitle[0], draggedTitle[1]) : "",
		legendAt ? paintLegend(entries, notes, legendAt[0], legendAt[1]).markup : ""
	].join("");
	const heading = drawTitle && !draggedTitle ? paintTitle(title, logo, padding, padding) : "";
	return {
		width,
		height,
		payload,
		markup: heading + `<g transform="${shift}">${body}</g>`
	};
}
// src/cli.ts
/**
* The Node entry point `c4 render` drives.
*
* Reads a view graph payload as JSON on stdin, or `{panels: [{title,
* payload}]}` for several views in one drawing, and writes an SVG document
* to stdout — one process per diagram, no server, no browser. Python owns
* parsing and view semantics; this owns layout and painting, so neither
* side re-implements the other.
*
* Usage: node diagram-render.mjs [--title "..."] [--padding 24]
*                                 [--no-title] [--no-legend]
*                                 [--perspective "Security"] < graph.json
*/
/**
* elkjs, loaded from the copy shipped beside this script in the Python
* package (PP-277). The build leaves it out of this bundle so the wheel
* carries one copy, which the Studio is served too. The path is computed
* rather than written as a literal so the bundler does not inline it.
*/
async function loadElk() {
	const here = dirname(fileURLToPath(import.meta.url));
	return new (createRequire(import.meta.url)(join(here, "elk.bundled.js")))();
}
function parseArgs(argv) {
	const options = {};
	for (let i = 0; i < argv.length; i++) if (argv[i] === "--title") options.title = argv[++i];
	else if (argv[i] === "--padding") options.padding = Number(argv[++i]);
	else if (argv[i] === "--no-title") options.showTitle = false;
	else if (argv[i] === "--no-legend") options.showLegend = false;
	else if (argv[i] === "--perspective") options.perspective = argv[++i];
	return options;
}
async function readStdin() {
	const chunks = [];
	for await (const chunk of process.stdin) chunks.push(Buffer.from(chunk));
	return Buffer.concat(chunks).toString("utf8");
}
async function main() {
	const options = parseArgs(process.argv.slice(2));
	const raw = await readStdin();
	if (!raw.trim()) throw new Error("no graph payload on stdin");
	const given = JSON.parse(raw);
	process.stdout.write("panels" in given ? await renderPanels(given.panels, {
		...options,
		loadElk
	}) : await renderSvg(given, {
		...options,
		loadElk
	}));
}
main().catch((error) => {
	process.stderr.write(`diagram-render: ${error instanceof Error ? error.message : String(error)}\n`);
	process.exit(1);
});
