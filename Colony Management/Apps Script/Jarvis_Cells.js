/* Jarvis_Cells -- named cells on the master sheet, written for a person
   (asked 2026-12-17: "update the schedule that they were perfused by
   Sylvia today").

   body.cells: [{ mouse: "1609", column: "Perfuse", offset: 0, value: "12/17/2026" }]
     column  a header in row 1; the first column with that name
     offset  0 = that column, 1 = the next (its Time), 2 = its Lead
   mode "preview" changes nothing; "apply" writes. Either way the answer
   lists each cell with what it held before. Every cell is checked before
   any is written: an unknown mouse, a duplicated mouse or an unknown
   column refuses the whole call. Data validation still applies, so a
   value a dropdown does not allow is refused by the sheet itself.
*/
function cellsFromJarvis_(body) {
  const sheet = getSyncSheet_();
  if (!sheet) throw new Error('the master sheet was not found');
  const data = sheet.getDataRange().getValues();
  const head = data[0].map(function (h) { return String(h).trim(); });
  const idIdx = head.indexOf('Mouse ID');
  if (idIdx < 0) throw new Error('no "Mouse ID" column');
  const rows = {};
  for (let r = 1; r < data.length; r++) {
    const id = String(data[r][idIdx]).trim();
    if (!id) continue;
    (rows[id] = rows[id] || []).push(r);
  }
  const cells = body.cells || [];
  if (!cells.length || cells.length > 60) throw new Error('send 1 to 60 cells');
  const plan = cells.map(function (c) {
    const id = String(c.mouse || '').trim();
    const at = rows[id];
    if (!at) throw new Error('mouse ' + id + ' has no row');
    if (at.length > 1) throw new Error('mouse ' + id + ' has ' + at.length + ' rows');
    const base = head.indexOf(String(c.column || '').trim());
    if (base < 0) throw new Error('no column "' + c.column + '"');
    const col = base + (Number(c.offset) || 0);
    if (col >= head.length) throw new Error('column "' + c.column + '" + ' + c.offset + ' is past the sheet');
    return { mouse: id, column: c.column, header: head[col], offset: Number(c.offset) || 0,
             row: at[0] + 1, col: col + 1, from: String(data[at[0]][col]), to: c.value };
  });
  const apply = body.mode === 'apply';
  if (apply) {
    plan.forEach(function (p) { sheet.getRange(p.row, p.col).setValue(p.to); });
    SpreadsheetApp.flush();
  }
  return { ok: true, mode: apply ? 'apply' : 'preview', sheet: sheet.getName(), cells: plan };
}
