# wx GUI accessibility audit status

This note records current implementation facts and open human verification. It
does not claim a screen-reader or visual accessibility acceptance result.

## Current terminal surface

The wx terminal embeds `wx.html2.WebView` and renders terminal content with
xterm.js. Its hidden textarea receives terminal input, and the wx shell exposes
the terminal workspace through a labelled notebook page. These implementation
details are covered by source and runtime tests, including the R19 native
terminal test.

## Not evaluated

Screen-reader semantics have not been evaluated for terminal cells, ANSI color
changes, or alternate-screen content. We have not completed an OS-level
accessibility-tree review or a human screen-reader walkthrough.

Automated physical keyboard acceptance is recorded separately from manual
accessibility acceptance. A passing physical keyboard acceptance does not
establish screen-reader support or usability.

## Manual follow-up

On Windows and Linux, use the native screen reader and keyboard to check the
terminal, notebook navigation, connection dialog, Jobs table, file browser,
editor, and transfer controls. Record operating-system and wx versions, the
screen-reader version, steps, results, and screenshots or logs for each finding.
