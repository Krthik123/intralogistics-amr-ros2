# Algorithm card: tools/check_learning_coverage.py

## 1. Purpose

Fail the build when a file in a POC has no complete plain-words card, so Karthik can explain every part of the code from its cards.

## 2. Inputs and outputs

- Inputs: the repository root (found from this file's location, or given with --root), and the three POC folders under projects/ (poc1-omnisort-vla, poc2-intralogistics-amr, poc-shared). Each folder's source, launch and config files, and each card under its learn/algorithms/ folder.
- Output: printed lines starting with FAIL, each with the file, the problem and the fix; or one OK line with the file count. Exit status 0 when all pass, 1 when any fail.
- Units: none; it counts files and lines of text.

## 3. Algorithm

1. Start at the repository root and make a list of the POC folders that exist; a missing folder is skipped, not failed. `tools/check_learning_coverage.py:main`
2. Walk each POC folder, skipping folders such as .venv, results and learn, and keep every .py, Dockerfile, Makefile and config file (yaml, json, xml and similar). `tools/check_learning_coverage.py:list_covered_files`
3. Decide whether one file needs a card, by its name and suffix. `tools/check_learning_coverage.py:is_covered_file`
4. Build the card's expected path: learn/algorithms/ plus the file's path with slashes turned into double underscores, plus .md. `tools/check_learning_coverage.py:card_path`
5. If the card is missing, record a failure that names the file and the template to copy. `tools/check_learning_coverage.py:main`
6. Read the card's level-2 and deeper headings, and check that each of the six required sections is present. `tools/check_learning_coverage.py:_headings`
7. Take the lines under the Algorithm heading, up to the next heading of the same or higher level. `tools/check_learning_coverage.py:_section_lines`
8. Group each numbered line with the lines after it, until the next numbered line, into one step. `tools/check_learning_coverage.py:check_card`
9. For each step, find its pointers (a source file name, a colon, then a function name, all in backticks), and record a failure when a step has none. `tools/check_learning_coverage.py:check_card`
10. Parse the pointed-to file with Python's ast module and list its top-level functions and classes, and each class's methods as Class.method. `tools/check_learning_coverage.py:defined_names`
11. Check the pointer: the file must exist inside the POC folder and the name must be in that list. `tools/check_learning_coverage.py:check_pointer`

## 4. Parameters and decisions

- POC_FOLDERS, SOURCE_SUFFIXES, CONFIG_SUFFIXES, CONFIG_NAMES, SKIP_DIRS: which files count. Set by the B0 coder from the plan's rule "every .py, launch and config file". Not a Karthik decision.
- REQUIRED_SECTIONS: the six section names from learn/CARD_TEMPLATE.md. Set by the plan.
- The depth of each card is not measured here; the Tutor judges it in step 3 of each block.

## 5. What breaks

- A SKIP_DIRS entry too broad (for example skipping "tests"): a real file escapes the check and a missing card goes unnoticed.
- A pointer regular expression that misses a backtick: the step counts as having no pointer and the build fails, which is a loud error, not a silent miss.
- A class method missing from defined_names: a correct pointer is reported as wrong; the fix is to read the method list in step 10.
- Section matching by key word: a heading that mentions "algorithm" early can hide a missing section. Level-1 titles are skipped to avoid this.

## 6. Diagram

```mermaid
flowchart TD
    M[main] --> W[list_covered_files]
    W --> F[is_covered_file]
    M --> C[card_path]
    M --> K[check_card]
    K --> H[_headings]
    K --> S[_section_lines]
    K --> P[check_pointer]
    P --> D[defined_names]
```
