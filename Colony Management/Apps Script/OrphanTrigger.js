/**
 * ORPHANED DAILY TRIGGER
 * ======================
 * A daily time-driven trigger on this project calls dailyBatchSync. No version
 * of this script has ever had that function (versions 1-4 and the repo were
 * checked on 2026-12-25), so Google failed the trigger on 21 and 22 December
 * with "Script function not found: dailyBatchSync".
 *
 * Nothing here needs a daily batch: the onEditSync trigger keeps the calendar
 * current, and the VOS and SoftMouse syncs run from the Lab Tools menu.
 *
 * This function does nothing, on purpose. It stops the failures without asking
 * for a new permission: deleting the trigger from code would need ScriptApp,
 * a scope nobody has granted, and every menu user would be asked to authorize
 * again.
 *
 * To remove the trigger itself, the account that made it opens Extensions >
 * Apps Script > Triggers (the clock icon), finds dailyBatchSync and deletes it.
 * After that this file can go.
 */
function dailyBatchSync() {
  console.log('dailyBatchSync: orphaned daily trigger fired; nothing to do. ' +
              'Delete it under Extensions > Apps Script > Triggers.');
}
