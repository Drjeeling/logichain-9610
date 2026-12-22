/**
 * 报关单预览模式：把左侧表单填成 declaration dict，
 * 调 /api/declaration/build 拿 payload.form，复用 decl_form.js 渲染 A4 单证。
 * 不依赖主系统的 Agent 流程。
 */
(function () {
    'use strict';

    // 表单 id → declaration_dict 字段名
    const FIELD_MAP = {
        f_cargo_spec: 'cargo_spec',
        f_cargo_common: 'cargo_common',
        f_hs_code: 'hs_code',
        f_material: 'material',
        f_quantity: 'quantity',
        f_unit: 'unit',
        f_unit_price: 'unit_price',
        f_currency: 'currency',
        f_trade_mode: 'trade_mode',
        f_clear_date: 'clear_date',
        f_order_id: 'order_id',
        f_logistics_no: 'logistics_no',
        f_platform: 'platform',
        f_shipper: 'shipper',
        f_consignee: 'consignee',
        f_from_port: 'from_port',
        f_dest_country: 'dest_country',
        f_dest_port: 'dest_port',
        f_gross_weight: 'gross_weight',
        f_net_weight: 'net_weight',
        f_package_count: 'package_count',
        f_package_type: 'package_type',
    };

    const NUM_KEYS = new Set([
        'quantity', 'unit_price', 'gross_weight', 'net_weight', 'package_count',
    ]);

    const DEFAULTS = {};
    Object.entries(FIELD_MAP).forEach(([id, key]) => {
        const el = document.getElementById(id);
        if (el) DEFAULTS[key] = el.value;
    });

    function collect() {
        const decl = {};
        Object.entries(FIELD_MAP).forEach(([id, key]) => {
            const el = document.getElementById(id);
            if (!el) return;
            let v = el.value;
            if (v === '' || v === null) return;
            if (NUM_KEYS.has(key)) {
                const n = Number(v);
                if (isFinite(n)) v = n;
            }
            decl[key] = v;
        });

        // 派生：总价、总重、原产国、境内货源地
        if (decl.quantity != null && decl.unit_price != null) {
            decl.total_price = Math.round(decl.quantity * decl.unit_price * 100) / 100;
            decl.total_usd = decl.total_price;
        }
        if (decl.quantity != null) decl.tonnage = decl.quantity;
        if (!decl.origin_country) decl.origin_country = '中国';
        if (!decl.production_sales_unit) decl.production_sales_unit = decl.shipper || '';
        return decl;
    }

    function showError(msg) {
        const box = document.getElementById('pvErr');
        if (!box) return;
        if (!msg) {
            box.style.display = 'none';
            box.textContent = '';
            return;
        }
        box.textContent = msg;
        box.style.display = 'block';
    }

    let busy = false;

    async function buildPreview() {
        if (busy) return;
        busy = true;
        const btn = document.getElementById('pvBuild');
        const sheet = document.getElementById('pvSheet');
        if (btn) { btn.disabled = true; btn.textContent = '生成中…'; }
        showError('');
        try {
            const decl = collect();
            const res = await fetch('/api/declaration/build', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ declaration: decl, edits: {}, meta: {} }),
            });
            if (!res.ok) throw new Error('HTTP ' + res.status);
            const data = await res.json();
            const payload = data && data.payload;
            if (!payload) throw new Error('返回数据为空');
            if (!payload.form || !payload.form.header) {
                throw new Error('单证版式数据为空，请检查服务端 form_layout');
            }
            sheet.innerHTML = renderDeclFormSheet(payload);
            // 记录本次 payload，供打印使用
            window.__pvPayload = payload;
        } catch (e) {
            const msg = String((e && e.message) || e);
            showError('生成失败：' + msg);
            if (sheet) sheet.innerHTML = '';
        } finally {
            busy = false;
            if (btn) { btn.disabled = false; btn.textContent = '生成预览'; }
        }
    }

    function printPreview() {
        if (!window.__pvPayload) return;
        document.body.classList.add('df-printing');
        setTimeout(() => {
            window.print();
            document.body.classList.remove('df-printing');
        }, 60);
    }

    function resetForm() {
        Object.entries(FIELD_MAP).forEach(([id, key]) => {
            const el = document.getElementById(id);
            if (el && DEFAULTS[key] !== undefined) el.value = DEFAULTS[key];
        });
        buildPreview();
    }

    document.getElementById('pvBuild').addEventListener('click', buildPreview);
    document.getElementById('pvPrint').addEventListener('click', printPreview);
    document.getElementById('pvReset').addEventListener('click', resetForm);

    // 输入改动后自动重算（防抖 500ms），打字时不用反复点按钮
    let timer = null;
    Object.keys(FIELD_MAP).forEach(id => {
        const el = document.getElementById(id);
        if (!el) return;
        el.addEventListener('input', () => {
            clearTimeout(timer);
            timer = setTimeout(buildPreview, 500);
        });
        el.addEventListener('change', () => {
            clearTimeout(timer);
            timer = setTimeout(buildPreview, 200);
        });
    });

    // 首屏直接渲染默认示例
    buildPreview();
})();
