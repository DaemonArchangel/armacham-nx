# Optional game build input

The game build on main accepts `ci-input/default.xex` as an alternative to
the game-input release asset. Only upload an executable here if you have
permission to redistribute it: everything committed to this public repository
is publicly accessible and remains in Git history even after deletion.

The supported input is 19,251,200 bytes and must match SHA-256
`e7fccdf6dd57bb58d10efbdd0b2ca567b8cece5b6a3fc696c7fca879aaea2792`.
A push containing the file triggers the trace build. The workflow validates
the actual hash before codegen. No file is included in this commit.
