"use strict";

(() => {
  function create({terminal, postToPython}) {
    const getBufferText = () => {
      try {
        const buffer = terminal.buffer.active;
        const totalRows = buffer.baseY + terminal.rows;
        const lines = [];
        for (let i = 0; i < totalRows; i++) {
          const line = buffer.getLine(i);
          if (line) lines.push(line.translateToString(true));
        }
        return lines.join("\n");
      } catch (error) {
        return "";
      }
    };
    const getScreenState = () => {
      try {
        const buffer = terminal.buffer.active;
        const totalRows = buffer.baseY + terminal.rows;
        const lines = [];
        for (let i = 0; i < Math.min(totalRows, 500); i++) {
          const line = buffer.getLine(i);
          if (!line) continue;
          const text = line.translateToString(true);
          const attrs = [];
          for (let c = 0; c < text.length; c++) {
            const cell = line.getCell(c);
            if (!cell) continue;
            const fg = cell.getFgColor();
            const bg = cell.getBgColor();
            const fgMode = cell.isFgDefault() ? "default" : (cell.isFgRgb() ? "rgb" : "color");
            attrs.push({ch: text[c], fg, bg, fgMode});
          }
          lines.push({text, attrs});
        }
        return {
          cols: terminal.cols,
          rows: terminal.rows,
          bufferType: buffer.type,
          cursorX: buffer.cursorX,
          cursorY: buffer.cursorY,
          baseY: buffer.baseY,
          viewportY: buffer.viewportY,
          totalRows,
          lines,
        };
      } catch (error) {
        return {error: String(error)};
      }
    };
    const inputEvents = {keydown: 0, beforeinput: 0, input: 0};
    for (const name of Object.keys(inputEvents)) {
      document.addEventListener(name, () => { inputEvents[name]++; }, true);
    }
    const requestDiagnostics = (request) => {
      if (!Number.isSafeInteger(request) || request < 1) return;
      const element = document.activeElement;
      postToPython({
        type: "terminal-diagnostics",
        request,
        focus: {insideTerminal: !!(element && element.closest && element.closest(".xterm"))},
        inputEvents,
      });
    };
    const requestScreenState = (request) => {
      terminal.write("", () => postToPython({
        type: "native-screen-response",
        request,
        value: getScreenState(),
        bufferText: getBufferText(),
      }));
    };
    return {getBufferText, getScreenState, requestDiagnostics, requestScreenState};
  }

  window.hpcDiagnostics = {create};
})();
