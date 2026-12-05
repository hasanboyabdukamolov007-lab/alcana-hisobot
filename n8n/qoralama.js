// =====================================================================
// Alcana hisobot boti → 1C: oylik bonus/jarima QORALAMA hujjatlari (OData)
// n8n «Code» node ichida ishlaydi (Run Once for All Items).
// Kiruvchi: bot yuborgan JSON (webhook body). Chiquvchi: botga javob.
//   {"ok": true, "hujjatlar": [{"turi": "bonus", "nomer": "..."}]}
//   {"ok": false, "otkazilgan": true, "error": "..."}  — hujjat o'tkazilgan, tegilmaydi
//   {"ok": false, "error": "..."}                      — boshqa xato, bot keyinroq qayta urinadi
// Hujjatlar faqat YOZILADI (POST/PATCH), O'TKAZILMAYDI — buxgalter tekshirib o'zi o'tkazadi.
// =====================================================================

// ======================= SOZLAMALAR (1C dasturchi to'ldiradi) =======================
const CFG = {
  // OData manzili: http://<server>/<baza>/odata/standard.odata
  baseUrl: 'http://192.168.1.10/zup/odata/standard.odata',
  user: 'alcana_bot',          // faqat shu ikki hujjatni YOZISH huquqi bor 1C foydalanuvchi
  password: '',
  employeeCatalog: 'Catalog_Сотрудники',   // tabel raqami — Code
  employeeCodeField: 'Code',
  docs: {
    bonus: {                               // hisoblash (premiya) hujjati
      entity: 'Document_Премия',           // ЗАМЕНИТЬ: hujjat turi
      table: 'Начисления',                 // ЗАМЕНИТЬ: jadval qismi
      employeeField: 'Сотрудник_Key',
      amountField: 'Результат',            // ЗАМЕНИТЬ: summa rekviziti
      header: {                            // ЗАМЕНИТЬ: majburiy rekvizitlar ({oy} — oyning 1-kuni)
        'МесяцНачисления': '{oy}',
        // 'Организация_Key': '00000000-0000-0000-0000-000000000000',
      },
      rowExtra: {
        // 'ВидРасчета_Key': '00000000-0000-0000-0000-000000000000',
      },
    },
    jarima: {                              // ushlab qolish hujjati
      entity: 'Document_РазовоеУдержание', // ЗАМЕНИТЬ
      table: 'Удержания',                  // ЗАМЕНИТЬ
      employeeField: 'Сотрудник_Key',
      amountField: 'Результат',            // ЗАМЕНИТЬ
      header: {
        'МесяцНачисления': '{oy}',
      },
      rowExtra: {},
    },
  },
};
// ====================================================================================

const http = this.helpers.httpRequest.bind(this.helpers);
const input = $input.first().json;
const data = input.body || input;

function odataUrl(path, query) {
  const q = Object.entries(Object.assign({ $format: 'json' }, query || {}))
    .map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&');
  return `${CFG.baseUrl.replace(/\/$/, '')}/${encodeURI(path)}?${q}`;
}

async function call(method, path, query, body) {
  try {
    return await http({
      method, url: odataUrl(path, query), json: true, body,
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      auth: CFG.user ? { username: CFG.user, password: CFG.password } : undefined,
    });
  } catch (e) {
    const detail = (e.response && (e.response.body || e.response.data)) || e.description || e.message;
    throw new Error(`1C ${method} ${path}: ${typeof detail === 'string' ? detail : JSON.stringify(detail)}`.slice(0, 500));
  }
}

const employeeCache = {};
async function employeeKey(tabel, fish) {
  if (employeeCache[tabel]) return employeeCache[tabel];
  const safe = String(tabel).replace(/'/g, "''");
  const res = await call('GET', CFG.employeeCatalog,
    { $filter: `${CFG.employeeCodeField} eq '${safe}' and DeletionMark eq false`, $select: 'Ref_Key', $top: '1' });
  const row = (res.value || [])[0];
  if (!row) throw new Error(`1C da tabel raqami ${tabel} bo'lgan xodim topilmadi (${fish})`);
  employeeCache[tabel] = row.Ref_Key;
  return row.Ref_Key;
}

function fillTemplate(obj, monthStart) {
  const out = {};
  for (const [k, v] of Object.entries(obj || {})) out[k] = v === '{oy}' ? monthStart : v;
  return out;
}

async function findDraft(doc, marker, monthStart) {
  // Comment cheksiz satr — 1C filtri bunday maydonda ishlamasligi mumkin, shuning uchun sana bo'yicha olib,
  // belgini (marker) shu yerda tekshiramiz.
  const res = await call('GET', doc.entity, {
    $filter: `Date ge datetime'${monthStart}' and DeletionMark eq false`,
    $select: 'Ref_Key,Number,Posted,Comment', $top: '1000',
  });
  return (res.value || []).find((d) => String(d.Comment || '').startsWith(marker)) || null;
}

async function main() {
  if (!data || !/^\d{4}-\d{2}$/.test(String(data.oy || ''))) {
    return { ok: false, error: "So'rovda 'oy' yo'q yoki noto'g'ri" };
  }
  const monthStart = `${data.oy}-01T00:00:00`;
  const asOf = `${data.hisob_sanasi || data.oy + '-01'}T00:00:00`;
  const hujjatlar = [];

  // Avval ikkala hujjatni tekshiramiz: biri o'tkazilgan bo'lsa — hech narsani o'zgartirmaymiz
  const found = {};
  for (const kind of Object.keys(CFG.docs)) {
    const marker = `[alcana-bot ${data.oy} ${kind}]`;
    const existing = await findDraft(CFG.docs[kind], marker, monthStart);
    if (existing && existing.Posted) {
      return { ok: false, otkazilgan: true, error: `${CFG.docs[kind].entity} №${existing.Number} allaqachon o'tkazilgan` };
    }
    found[kind] = { marker, existing };
  }

  for (const kind of Object.keys(CFG.docs)) {
    const doc = CFG.docs[kind];
    const { marker, existing } = found[kind];
    const rows = [];
    for (const x of data.xodimlar || []) {
      const amount = kind === 'bonus' ? x.bonus : x.jarima;
      if (!amount) continue;
      rows.push(Object.assign({
        LineNumber: String(rows.length + 1),
        [doc.employeeField]: await employeeKey(x.tabel, x.fish),
        [doc.amountField]: amount,
      }, doc.rowExtra || {}));
    }
    if (!rows.length && !existing) continue;

    const body = Object.assign({}, fillTemplate(doc.header, monthStart), {
      Comment: `${marker} Qoralama, bot ${data.hisob_sanasi || ''} holatiga to'ldirdi. Tekshirib o'tkazing.`,
      [doc.table]: rows,
    });
    let saved;
    if (existing) {
      saved = await call('PATCH', `${doc.entity}(guid'${existing.Ref_Key}')`, {}, body);  // jadval to'liq almashadi
    } else {
      body.Date = asOf;
      saved = await call('POST', doc.entity, {}, body);                                    // O'TKAZILMAYDI
    }
    hujjatlar.push({ turi: kind, nomer: (saved && saved.Number) || (existing && existing.Number) || '' });
  }
  return { ok: true, hujjatlar };
}

let result;
try {
  result = await main();
} catch (e) {
  result = { ok: false, error: String(e.message || e).slice(0, 500) };
}
return [{ json: result }];
