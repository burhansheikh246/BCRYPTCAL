"""Trump Venture Calculator - v0.2

Rebuilt from the v0.1 APK (same maths, see calc.py) with:
  * crash-safe recalculation + crash.log in the app's data folder
  * inputs remembered between launches
  * adjustable stop-loss % and TP1 / TP2 multiples (defaults = old fixed values)
  * extra outputs: loss at SL, net at TP1 / TP2, SL-beyond-liquidation warning
  * "Copy summary" button
  * keyboard no longer covers the field you are typing in
  * edge-to-edge safe padding for Android 15+ phones (e.g. Honor X9d)
  * readable focused-input colour
"""
import json
import os
import traceback

from kivy.app import App
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.properties import DictProperty, NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.utils import platform

import calc
from calc import (
    safe_float, fmt_num, fmt_money, fmt_money0, fmt_pkr0, fmt_pct_ratio,
    fmt_price, fmt_lev, pct_from_liq_factor, liq_price_from_factor,
)

THEME = {
    "bg": "#17191d", "panel": "#23262d", "border": "#515b6b", "accent": "#2f3540",
    "text": "#edf1f7", "good": "#35c46b", "bad": "#ff7676",
    "entry_fill": "#395445",
    "focus_fill": "#2e6a4b",      # v0.1 used #cfeec9 (light text on light green)
    "box_bg": "#2a2e36", "header_box": "#343a45",
}

GLOBAL_INPUTS = ["balance_usd", "balance_pkr", "leverage", "fx_pkr", "fee_pct",
                 "sl_pct", "tp1_r", "tp2_r"]
SIDE_INPUTS = ["entry", "mark", "target_usd", "target_roi", "target_liq_pct", "target_liq_px"]
SIDES = ("long", "short")
# Set to False if you ever see an empty band at the top of the screen
# (it means the toolkit already handles the status bar for you).
USE_SAFE_AREA = True

INPUT_NAMES = GLOBAL_INPUTS + [f"{s}_{k}" for s in SIDES for k in SIDE_INPUTS]
DEFAULTS = {"balance_usd": "350", "leverage": "50", "fx_pkr": "280", "fee_pct": "15",
            "sl_pct": "0.7", "tp1_r": "2", "tp2_r": "4"}

KV = """
#:import dp kivy.metrics.dp

<LabelTitle@Label>:
    bold: True
    color: app.rgba(app.theme['text'])
    size_hint_y: None
    height: dp(28)
    halign: 'left'
    text_size: self.size

<SmallLabel@Label>:
    color: app.rgba(app.theme['text'])
    size_hint_y: None
    height: dp(24)
    halign: 'left'
    text_size: self.size

<OutLabel@Label>:
    color: app.rgba(app.theme['text'])
    size_hint_y: None
    height: dp(24)
    halign: 'left'
    text_size: self.size

<WarnLabel@Label>:
    color: app.rgba(app.theme['bad'])
    bold: True
    size_hint_y: None
    height: dp(44)
    halign: 'left'
    valign: 'top'
    text_size: self.size

<GreenInput@TextInput>:
    multiline: False
    size_hint_y: None
    height: dp(34)
    padding: [dp(8), dp(8), dp(8), dp(8)]
    background_normal: ''
    background_active: ''
    background_color: 0,0,0,0
    foreground_color: app.rgba(app.theme['text'])
    cursor_color: app.rgba(app.theme['text'])
    selection_color: 0.2, 0.7, 0.4, 0.4
    write_tab: False
    canvas.before:
        Color:
            rgba: app.rgba(app.theme['focus_fill'] if self.focus else app.theme['entry_fill'])
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(4)]
        Color:
            rgba: app.rgba(app.theme['good'])
        Line:
            rounded_rectangle: (self.x, self.y, self.width, self.height, dp(4))
            width: 1.2

<CellHeader@Label>:
    bold: True
    color: app.rgba(app.theme['text'])
    canvas.before:
        Color:
            rgba: app.rgba(app.theme['header_box'])
        Rectangle:
            pos: self.pos
            size: self.size
        Color:
            rgba: app.rgba(app.theme['border'])
        Line:
            rectangle: (self.x, self.y, self.width, self.height)
    halign: 'center'
    valign: 'middle'
    text_size: self.size

<CellValue@Label>:
    bold: True
    color: app.rgba(app.theme['good'])
    canvas.before:
        Color:
            rgba: app.rgba(app.theme['box_bg'])
        Rectangle:
            pos: self.pos
            size: self.size
        Color:
            rgba: app.rgba(app.theme['border'])
        Line:
            rectangle: (self.x, self.y, self.width, self.height)
    halign: 'center'
    valign: 'middle'
    text_size: self.size

<PrimaryButton@Button>:
    size_hint_y: None
    height: dp(38)
    background_normal: ''
    background_down: ''
    background_color: 0,0,0,0
    color: app.rgba(app.theme['text'])
    bold: True
    canvas.before:
        Color:
            rgba: app.rgba(app.theme['accent'])
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(4)]
        Color:
            rgba: app.rgba(app.theme['border'])
        Line:
            rounded_rectangle: (self.x, self.y, self.width, self.height, dp(4))
            width: 1.0

<SectionCard@BoxLayout>:
    orientation: 'vertical'
    spacing: dp(6)
    padding: dp(10)
    size_hint_y: None
    height: self.minimum_height
    canvas.before:
        Color:
            rgba: app.rgba(app.theme['panel'])
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(6)]
        Color:
            rgba: app.rgba(app.theme['border'])
        Line:
            rounded_rectangle: (self.x, self.y, self.width, self.height, dp(6))
            width: 1.0

<SideCard@SectionCard>:
    prefix: ''
    title: ''
    LabelTitle:
        text: root.title
    GridLayout:
        cols: 4
        size_hint_y: None
        height: self.minimum_height
        spacing: dp(6)
        row_default_height: dp(34)
        row_force_default: True
        SmallLabel: text: 'Entry'
        GreenInput: id: entry
        SmallLabel: text: 'Target USD'
        GreenInput: id: target_usd
        SmallLabel: text: 'Mark'
        GreenInput: id: mark
        SmallLabel: text: 'Target ROI%'
        GreenInput: id: target_roi
        Widget:
        Widget:
        SmallLabel: text: 'Target Liq%'
        GreenInput: id: target_liq_pct
        Widget:
        Widget:
        SmallLabel: text: 'Target LiqPx'
        GreenInput: id: target_liq_px
    GridLayout:
        cols: 2
        size_hint_y: None
        height: self.minimum_height
        spacing: dp(4)
        row_default_height: dp(24)
        row_force_default: True
        SmallLabel: text: 'Qty'
        OutLabel: id: qty
        SmallLabel: text: 'SL'
        OutLabel: id: sl
        SmallLabel: text: 'TP1'
        OutLabel: id: tp1
        SmallLabel: text: 'TP2'
        OutLabel: id: tp2
        SmallLabel: text: 'Liq'
        OutLabel: id: liq
        SmallLabel: text: 'Fees'
        OutLabel: id: fees
        SmallLabel: text: 'Loss @ SL'
        OutLabel: id: loss_sl
        SmallLabel: text: 'Net @ TP1'
        OutLabel: id: net_tp1
        SmallLabel: text: 'Net @ TP2'
        OutLabel: id: net_tp2
        SmallLabel: text: 'Px@Target$'
        OutLabel: id: px_usd
        SmallLabel: text: 'Px@Target%'
        OutLabel: id: px_roi
        SmallLabel: text: 'Lev@TargetLiq'
        OutLabel: id: lev_target
    LabelTitle:
        text: 'NET'
    GridLayout:
        cols: 3
        size_hint_y: None
        height: dp(68)
        spacing: dp(4)
        CellHeader: text: 'USD'
        CellHeader: text: 'PKR'
        CellHeader: text: 'ROI'
        CellValue: id: net_usd; text: '-'
        CellValue: id: net_pkr; text: '-'
        CellValue: id: net_roi; text: '-'
    PrimaryButton:
        text: 'Clear ' + root.title.title()
        on_release: app.clear_side(root.prefix)

<Root>:
    orientation: 'vertical'
    padding: [0, app.safe_top, 0, 0]
    canvas.before:
        Color:
            rgba: app.rgba(app.theme['bg'])
        Rectangle:
            pos: self.pos
            size: self.size
    ScrollView:
        do_scroll_x: False
        bar_width: dp(4)
        BoxLayout:
            orientation: 'vertical'
            size_hint_y: None
            height: self.minimum_height
            spacing: dp(10)
            padding: dp(10)

            SectionCard:
                LabelTitle:
                    text: 'GLOBAL'
                GridLayout:
                    cols: 2
                    size_hint_y: None
                    height: self.minimum_height
                    spacing: dp(8)
                    row_default_height: dp(34)
                    row_force_default: True
                    SmallLabel: text: 'Balance USD'
                    GreenInput: id: balance_usd
                    SmallLabel: text: 'Balance PKR'
                    GreenInput: id: balance_pkr
                    SmallLabel: text: 'Leverage'
                    GreenInput: id: leverage
                    SmallLabel: text: 'FX PKR'
                    GreenInput: id: fx_pkr
                    SmallLabel: text: 'Fee % Profit'
                    GreenInput: id: fee_pct
                    SmallLabel: text: 'SL % of entry'
                    GreenInput: id: sl_pct
                    SmallLabel: text: 'TP1 (x risk)'
                    GreenInput: id: tp1_r
                    SmallLabel: text: 'TP2 (x risk)'
                    GreenInput: id: tp2_r
                    SmallLabel: text: 'PP'
                    OutLabel: id: pp_value; bold: True
                PrimaryButton:
                    text: 'Clear All'
                    on_release: app.clear_all()

            GridLayout:
                cols: 2 if self.width > dp(900) else 1
                size_hint_y: None
                height: self.minimum_height
                spacing: dp(10)

                SideCard:
                    id: long_card
                    prefix: 'long'
                    title: 'LONG'

                SideCard:
                    id: short_card
                    prefix: 'short'
                    title: 'SHORT'

            SectionCard:
                LabelTitle:
                    text: 'GRAND RESULT'
                LabelTitle:
                    text: 'NET'
                GridLayout:
                    cols: 3
                    size_hint_y: None
                    height: dp(68)
                    spacing: dp(4)
                    CellHeader: text: 'USD'
                    CellHeader: text: 'PKR'
                    CellHeader: text: 'ROI'
                    CellValue: id: grand_net_usd; text: '-'
                    CellValue: id: grand_net_pkr; text: '-'
                    CellValue: id: grand_net_roi; text: '-'
                LabelTitle:
                    text: 'STATUS'
                OutLabel:
                    id: status_value
                    text: 'NO TRADE'
                    bold: True
                WarnLabel:
                    id: warn_value
                    text: ''
                PrimaryButton:
                    id: copy_btn
                    text: 'Copy summary'
                    on_release: app.copy_summary()

            Widget:
                size_hint_y: None
                height: app.safe_bottom + dp(24)
"""


class Root(BoxLayout):
    pass


class VentureCalcApp(App):
    title = "Trump Venture Calculator"
    theme = DictProperty(THEME)
    active_field = StringProperty("")
    last_balance_source = StringProperty("usd")
    last_liq_source = StringProperty("long_pct")
    safe_top = NumericProperty(0)
    safe_bottom = NumericProperty(0)

    # ------------------------------------------------------------------ setup
    def build(self):
        self._setting_text = False
        self._save_ev = None
        self.summary = ""
        if platform == "android":
            Window.softinput_mode = "below_target"   # keep the focused field above the keyboard
            if USE_SAFE_AREA:
                self.safe_top, self.safe_bottom = self.android_insets()
        Window.clearcolor = self.rgba(THEME["bg"])

        Builder.load_string(KV)
        root = Root()

        # flat name -> widget map ("long_entry", "short_sl", "balance_usd", ...)
        self.ids_map = dict(root.ids)
        for side in SIDES:
            card = root.ids[f"{side}_card"]
            for key, widget in card.ids.items():
                self.ids_map[f"{side}_{key}"] = widget

        self.bind_inputs()
        self.load_state()
        self.recalculate()
        return root

    def android_insets(self):
        """Status/navigation bar heights, only when Android forces edge-to-edge
        (device Android 15+ AND app targetSdk 35+). Returns pixels."""
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            sdk_int = autoclass("android.os.Build$VERSION").SDK_INT
            target = activity.getApplicationInfo().targetSdkVersion
            if sdk_int < 35 or target < 35:
                return 0, 0
            res = activity.getResources()

            def dimen(name):
                rid = res.getIdentifier(name, "dimen", "android")
                return res.getDimensionPixelSize(rid) if rid > 0 else 0

            return dimen("status_bar_height"), dimen("navigation_bar_height")
        except Exception:
            self.log_exc()
            return 0, 0

    def rgba(self, hex_color):
        value = hex_color.lstrip("#")
        return [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)] + [1]

    def bind_inputs(self):
        for name in INPUT_NAMES:
            widget = self.ids_map[name]
            widget.bind(text=lambda *_: self.recalculate())
            widget.bind(focus=lambda inst, val, n=name: self.on_focus(n, val))

    def on_focus(self, field_name, focused):
        if focused:
            self.active_field = field_name
            if field_name == "balance_usd":
                self.last_balance_source = "usd"
            elif field_name == "balance_pkr":
                self.last_balance_source = "pkr"
            elif field_name.endswith("target_liq_pct"):
                self.last_liq_source = field_name.replace("target_liq_pct", "pct")
            elif field_name.endswith("target_liq_px"):
                self.last_liq_source = field_name.replace("target_liq_px", "price")
        elif self.active_field == field_name:
            self.active_field = ""

    # ----------------------------------------------------------- persistence
    @property
    def state_path(self):
        return os.path.join(self.user_data_dir, "state.json")

    def load_state(self):
        data = {}
        try:
            with open(self.state_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception:
            data = {}
        texts = data.get("inputs") or dict(DEFAULTS)
        self._setting_text = True
        try:
            for name in INPUT_NAMES:
                self.ids_map[name].text = str(texts.get(name, DEFAULTS.get(name, "")))
        finally:
            self._setting_text = False
        self.last_balance_source = data.get("last_balance_source", "usd")
        self.last_liq_source = data.get("last_liq_source", "long_pct")

    def save_state(self, *_):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            payload = {
                "inputs": {n: self.ids_map[n].text for n in INPUT_NAMES},
                "last_balance_source": self.last_balance_source,
                "last_liq_source": self.last_liq_source,
            }
            tmp = self.state_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            os.replace(tmp, self.state_path)
        except Exception:
            self.log_exc()

    def schedule_save(self):
        if self._save_ev is not None:
            self._save_ev.cancel()
        self._save_ev = Clock.schedule_once(self.save_state, 1.0)

    def on_pause(self):
        self.save_state()
        return True

    def on_stop(self):
        self.save_state()

    def log_exc(self):
        try:
            os.makedirs(self.user_data_dir, exist_ok=True)
            path = os.path.join(self.user_data_dir, "crash.log")
            if os.path.exists(path) and os.path.getsize(path) > 100_000:
                os.remove(path)
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(traceback.format_exc() + "\n")
        except Exception:
            pass

    # --------------------------------------------------------------- helpers
    def set_text(self, name, value):
        widget = self.ids_map[name]
        if widget.text != value:
            self._setting_text = True
            try:
                widget.text = value
            finally:
                self._setting_text = False

    def clear_side(self, side):
        prefix = "long" if side == "long" else "short"
        for key in SIDE_INPUTS:
            self.set_text(f"{prefix}_{key}", "")
        self.recalculate()

    def clear_all(self):
        for side in SIDES:
            for key in SIDE_INPUTS:
                self.set_text(f"{side}_{key}", "")
        self.recalculate()

    def sync_balances(self, fx):
        usd = safe_float(self.ids_map["balance_usd"].text)
        pkr = safe_float(self.ids_map["balance_pkr"].text)
        if fx and fx > 0:
            if self.last_balance_source == "pkr" and pkr is not None:
                usd = pkr / fx
                if self.active_field != "balance_usd":
                    self.set_text("balance_usd", f"{usd:,.2f}")
            elif usd is not None:
                pkr = usd * fx
                if self.active_field != "balance_pkr":
                    self.set_text("balance_pkr", f"{pkr:,.2f}")
        return usd, pkr

    def sync_leverage_from_liq_targets(self, long_entry, short_entry,
                                       long_pct, long_price, short_pct, short_price):
        factor, side, mode = calc.pick_liq_source(
            self.last_liq_source, long_entry, short_entry,
            long_pct, long_price, short_pct, short_price)
        lev = safe_float(self.ids_map["leverage"].text)

        if factor is not None and factor > 0:
            lev = 1.0 / factor
            if self.active_field != "leverage":
                self.set_text("leverage", fmt_lev(lev))
            entry = long_entry if side == "long" else short_entry
            if mode == "pct" and self.active_field != f"{side}_target_liq_px":
                px = liq_price_from_factor(side == "long", entry, factor)
                if px is not None:
                    self.set_text(f"{side}_target_liq_px", f"{px:,.4f}")
            elif mode == "price" and self.active_field != f"{side}_target_liq_pct":
                pct = pct_from_liq_factor(factor)
                if pct is not None:
                    self.set_text(f"{side}_target_liq_pct", f"{pct:,.2f}")

        def side_factor(s, is_long, entry):
            prefer = "price" if self.last_liq_source == f"{s}_price" else "pct"
            return calc.derive_side_liq_factor(
                is_long, entry,
                safe_float(self.ids_map[f"{s}_target_liq_pct"].text),
                safe_float(self.ids_map[f"{s}_target_liq_px"].text), prefer)

        return lev, side_factor("long", True, long_entry), side_factor("short", False, short_entry)

    def autofill_mark_from_target_usd(self, side, is_long, entry, pp, fee_pct_profit, target_usd):
        if (entry is None or pp is None or fee_pct_profit is None or target_usd is None
                or entry <= 0 or pp <= 0):
            return safe_float(self.ids_map[f"{side}_mark"].text)
        qty = pp / entry
        target_mark = calc.calc_target_price(is_long, entry, qty, target_usd, fee_pct_profit)
        if target_mark is not None and self.active_field != f"{side}_mark":
            self.set_text(f"{side}_mark", f"{target_mark:,.4f}")
        return target_mark

    # ---------------------------------------------------------------- output
    def net_color(self, net):
        if net is not None and net > 0:
            return self.theme["good"]
        if net is not None and net < 0:
            return self.theme["bad"]
        return self.theme["text"]

    def set_side_outputs(self, side, res):
        m = self.ids_map
        m[f"{side}_qty"].text = fmt_num(res["qty"], 4)
        m[f"{side}_sl"].text = fmt_price(res["sl"])
        m[f"{side}_tp1"].text = fmt_price(res["tp1"])
        m[f"{side}_tp2"].text = fmt_price(res["tp2"])
        m[f"{side}_liq"].text = fmt_price(res["liq"])
        m[f"{side}_fees"].text = fmt_money(res["fees"])
        m[f"{side}_loss_sl"].text = fmt_money(res["loss_sl"])
        m[f"{side}_net_tp1"].text = fmt_money(res["net_tp1"])
        m[f"{side}_net_tp2"].text = fmt_money(res["net_tp2"])
        m[f"{side}_px_usd"].text = fmt_price(res["target_price_usd"])
        m[f"{side}_px_roi"].text = fmt_price(res["target_price_roi"])
        m[f"{side}_lev_target"].text = fmt_lev(res["target_leverage_liq"])
        color = self.rgba(self.net_color(res["net"]))
        for name, value in ((f"{side}_net_usd", fmt_money0(res["net"])),
                            (f"{side}_net_pkr", fmt_pkr0(res["pkr"])),
                            (f"{side}_net_roi", fmt_pct_ratio(res["roi"]))):
            m[name].text = value
            m[name].color = color
        m[f"{side}_fees"].color = color
        m[f"{side}_loss_sl"].color = self.rgba(self.theme["bad"]) if res["loss_sl"] else self.rgba(self.theme["text"])

    def recalculate(self):
        if self._setting_text:
            return
        try:
            self._recalculate()
        except Exception:
            self.log_exc()
            try:
                self.ids_map["status_value"].text = "ERROR (see crash.log)"
            except Exception:
                pass
        self.schedule_save()

    def _recalculate(self):
        m = self.ids_map
        fx = safe_float(m["fx_pkr"].text)
        bal_usd, _ = self.sync_balances(fx)

        long_entry = safe_float(m["long_entry"].text)
        short_entry = safe_float(m["short_entry"].text)
        lev, long_factor, short_factor = self.sync_leverage_from_liq_targets(
            long_entry, short_entry,
            safe_float(m["long_target_liq_pct"].text), safe_float(m["long_target_liq_px"].text),
            safe_float(m["short_target_liq_pct"].text), safe_float(m["short_target_liq_px"].text))

        fee_pct = safe_float(m["fee_pct"].text)
        fee_pct_profit = fee_pct / 100.0 if fee_pct is not None else None

        sl_pct = safe_float(m["sl_pct"].text)
        if sl_pct is None or not (0 < sl_pct < 100):
            sl_pct = calc.DEFAULT_SL_PCT
        tp1_r = safe_float(m["tp1_r"].text)
        if tp1_r is None or tp1_r <= 0:
            tp1_r = calc.DEFAULT_TP1_R
        tp2_r = safe_float(m["tp2_r"].text)
        if tp2_r is None or tp2_r <= 0:
            tp2_r = calc.DEFAULT_TP2_R

        pp = (bal_usd * lev if bal_usd is not None and lev is not None
              and bal_usd > 0 and lev > 0 else None)
        m["pp_value"].text = fmt_money(pp)

        results, warnings = {}, []
        for side, is_long, entry, factor in (("long", True, long_entry, long_factor),
                                             ("short", False, short_entry, short_factor)):
            target_usd = safe_float(m[f"{side}_target_usd"].text)
            target_roi = safe_float(m[f"{side}_target_roi"].text)
            mark = self.autofill_mark_from_target_usd(side, is_long, entry, pp, fee_pct_profit, target_usd)
            if mark is None:
                mark = safe_float(m[f"{side}_mark"].text)
            res = calc.calculate_trade(
                is_long, entry, mark, pp, bal_usd, lev, fx, fee_pct_profit,
                target_usd, target_roi, pct_from_liq_factor(factor), sl_pct, tp1_r, tp2_r)
            results[side] = res
            self.set_side_outputs(side, res)
            if res["warning"]:
                warnings.append(f"{side.title()}: {res['warning']}")

        net, net_pkr, net_roi, status = calc.grand_totals(list(results.values()), bal_usd, fx)
        color = self.rgba(self.theme["good"] if status == "PROFIT"
                          else self.theme["bad"] if status == "LOSS" else self.theme["text"])
        m["grand_net_usd"].text = fmt_money0(net)
        m["grand_net_pkr"].text = fmt_pkr0(net_pkr)
        m["grand_net_roi"].text = fmt_pct_ratio(net_roi)
        m["status_value"].text = status
        for name in ("grand_net_usd", "grand_net_pkr", "grand_net_roi", "status_value"):
            m[name].color = color
        m["warn_value"].text = ("WARNING - " + "; ".join(warnings)) if warnings else ""

        self.summary = self.build_summary(bal_usd, lev, pp, fx, results, net, net_pkr, net_roi, status)

    # --------------------------------------------------------------- summary
    def build_summary(self, bal, lev, pp, fx, results, net, net_pkr, net_roi, status):
        lines = [f"Balance {fmt_money(bal)} | Lev {fmt_lev(lev)}x | PP {fmt_money(pp)} | FX {fmt_num(fx)}"]
        for side in SIDES:
            r = results[side]
            if r["qty"] is None:
                continue
            entry = self.ids_map[f"{side}_entry"].text
            lines.append(
                f"{side.upper()} @ {entry}: Qty {fmt_num(r['qty'], 4)} | SL {fmt_price(r['sl'])} | "
                f"TP1 {fmt_price(r['tp1'])} | TP2 {fmt_price(r['tp2'])} | Liq {fmt_price(r['liq'])} | "
                f"Net {fmt_money(r['net'])} ({fmt_pct_ratio(r['roi'])})")
        lines.append(f"TOTAL: {fmt_money(net)} / PKR {fmt_pkr0(net_pkr)} / {fmt_pct_ratio(net_roi)} - {status}")
        return "\n".join(lines)

    def copy_summary(self):
        try:
            Clipboard.copy(self.summary or "")
            btn = self.ids_map["copy_btn"]
            btn.text = "Copied!"
            Clock.schedule_once(lambda *_: setattr(btn, "text", "Copy summary"), 1.5)
        except Exception:
            self.log_exc()


if __name__ == "__main__":
    VentureCalcApp().run()
