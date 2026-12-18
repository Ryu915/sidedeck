/** Acts out one key press from the Mac in a text box.
 *
 * execCommand is old, but it's the only way to type so that the browser's own undo
 * still works. It also sends the event React listens for. */
export function pressKey(box, { key, text, way, unit, select }, copy) {
  if (document.activeElement !== box) return
  const run = (command, value) => document.execCommand(command, false, value)
  const move = (extend) => {
    const { selectionStart: start, selectionEnd: end } = box
    // Like any text box, an arrow with text selected goes to that end of it.
    if (!extend && start !== end && unit === 'character') {
      const to = way === 'forward' ? end : start
      box.setSelectionRange(to, to)
    } else getSelection().modify(extend ? 'extend' : 'move', way, unit)
  }
  if (key === 'text') run('insertText', text)
  else if (key === 'move') move(select)
  else if (key === 'delete') {
    if (box.selectionStart === box.selectionEnd && unit !== 'character') move(true)
    run(way === 'forward' ? 'forwardDelete' : 'delete')
  } else if (key === 'all') box.select()
  else if (key === 'undo' || key === 'redo') run(key)
  else if (key === 'copy' || key === 'cut') {
    const chosen = box.value.slice(box.selectionStart, box.selectionEnd)
    if (!chosen) return
    copy(chosen)
    if (key === 'cut') run('delete')
  }
}
