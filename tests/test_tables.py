from engine.tables import find_tables, table_summary, to_html

BOX = """┌────────┬───────┐
│ Nome   │ Valor │
├────────┼───────┤
│ CPU    │ 12%   │
│ Disco  │ 80%   │
└────────┴───────┘""".split("\n")

POWERSHELL = """
Name        Id    CPU
----        --    ---
chrome    1234  12,50
code      5678   3,10
explorer   910
""".split("\n")

TASKLIST = """
Nome da imagem                 PID Nome da sessão  Sessão nº  Uso de memória
========================= ======== ================ =========== ============
System Idle Process              0 Services                   0         8 K
svchost.exe                   1204 Services                   0    24.512 K
""".split("\n")

MYSQL = """+----+-------+
| id | nome  |
+----+-------+
|  1 | Ana   |
|  2 | Bruno |
+----+-------+
2 rows in set""".split("\n")

MARKDOWN = """| Arquivo | Linhas |
|---------|-------:|
| a.py    | 10     |
| b.py    | 20     |""".split("\n")

DF = """Filesystem      Size  Used Avail Use% Mounted on
/dev/sda1        50G   20G   28G  42% /
tmpfs           3.9G     0  3.9G   0% /dev/shm""".split("\n")


def test_box_table_with_header():
	(t,) = find_tables(BOX)
	assert t.kind == "box" and t.confident
	assert t.header == ["Nome", "Valor"]
	assert t.rows == [["CPU", "12%"], ["Disco", "80%"]]
	assert t.row_lines == [3, 4]
	assert t.describe_row(0) == "Nome: CPU, Valor: 12%"


def test_powershell_format_table_with_empty_cell():
	(t,) = find_tables(POWERSHELL)
	assert t.kind == "dashes"
	assert t.header == ["Name", "Id", "CPU"]
	assert t.rows[0] == ["chrome", "1234", "12,50"]
	assert t.rows[2] == ["explorer", "910", ""]
	assert t.describe_row(2) == "Name: explorer, Id: 910"


def test_tasklist_with_equals_rule():
	(t,) = find_tables(TASKLIST)
	assert t.header[:2] == ["Nome da imagem", "PID"]
	assert t.rows[1][0] == "svchost.exe" and t.rows[1][1] == "1204"
	assert t.rows[1][4] == "24.512 K"


def test_mysql_ascii_and_markdown():
	(t,) = find_tables(MYSQL)
	assert t.kind == "ascii" and t.header == ["id", "nome"]
	assert t.rows == [["1", "Ana"], ["2", "Bruno"]]
	assert t.end == 6  # "2 rows in set" fica fora
	(m,) = find_tables(MARKDOWN)
	assert m.header == ["Arquivo", "Linhas"] and m.rows[1] == ["b.py", "20"]


def test_space_aligned_table_is_heuristic():
	(t,) = find_tables(DF)
	assert t.kind == "spaces" and not t.confident
	assert t.header == ["Filesystem", "Size", "Used", "Avail", "Use%", "Mounted on"]
	assert t.rows[0] == ["/dev/sda1", "50G", "20G", "28G", "42%", "/"]
	assert find_tables(DF, include_heuristic=False) == []


def test_prose_is_not_a_table():
	prose = [
		"O comando terminou com sucesso e gerou os arquivos.",
		"Verifique a pasta de saída antes de continuar o processo.",
		"Use --help para ver todas as opções disponíveis agora.",
	]
	assert find_tables(prose) == []
	assert find_tables(["a | b"]) == []


def test_html_has_headers_captions_and_text():
	page = to_html(["Antes da tabela"] + POWERSHELL + ["Depois"], "Get-Process")
	assert '<th scope="col">Name</th>' in page
	assert "<caption>Table 1: 3 rows, 3 columns</caption>" in page
	assert "<td>explorer</td><td>910</td><td></td>" in page
	assert page.index("Antes da tabela") < page.index("<table>") < page.index("Depois")
	assert "<h1>Get-Process</h1>" in page
	assert "No table found" in to_html(["só texto"], "x")


def test_generated_headers_and_summary():
	lines = ["┌───┬───┐", "│ a │ b │", "│ c │ d │", "└───┴───┘"]
	(t,) = find_tables(lines)
	assert t.header is None and t.headers() == ["Column 1", "Column 2"]
	assert t.describe_row(0) == "a, b"
	assert table_summary(find_tables(BOX)) == "Table with 2 rows and 2 columns. Press NVDA+Alt+T then T to browse it."
	assert table_summary(find_tables(DF)) is None


def test_get_childitem_and_docker_ps():
	gci = """
    Diretório: C:\\proj

Mode                 LastWriteTime         Length Name
----                 -------------         ------ ----
d-----        27/11/2026     00:09                docs
-a----        27/11/2026     00:10           1532 README.md
""".split("\n")
	(t,) = find_tables(gci, include_heuristic=False)
	assert t.header == ["Mode", "LastWriteTime", "Length", "Name"]
	assert t.rows[0] == ["d-----", "27/11/2026     00:09", "", "docs"]
	assert t.rows[1] == ["-a----", "27/11/2026     00:10", "1532", "README.md"]
	docker = [
		"CONTAINER ID   IMAGE     COMMAND                  STATUS         NAMES",
		"a1b2c3d4e5f6   nginx     \"/docker-entrypoint.…\"   Up 2 minutes   web",
		"0f9e8d7c6b5a   redis     \"docker-entrypoint.s…\"   Up 5 minutes   cache",
	]
	(d,) = find_tables(docker)
	assert d.header == ["CONTAINER ID", "IMAGE", "COMMAND", "STATUS", "NAMES"]
	assert d.rows[1][0] == "0f9e8d7c6b5a" and d.rows[1][4] == "cache"


def test_git_and_npm_output_not_tables():
	git = [
		"On branch main",
		"Your branch is up to date with 'origin/main'.",
		"",
		"Changes not staged for commit:",
		"  (use \"git add <file>...\" to update what will be committed)",
		"        modified:   README.md",
	]
	npm = ["added 120 packages, and audited 121 packages in 4s", "found 0 vulnerabilities"]
	assert find_tables(git) == [] and find_tables(npm) == []
