
import duckdb
from pathlib import Path

# Conectar ao banco
con = duckdb.connect("meridian.duckdb")

# Ler o arquivo SQL
sql = Path("02_analises.sql").read_text(encoding="utf-8")

# Executar cada bloco
for i, bloco in enumerate(sql.split(";"), 1):

    bloco = bloco.strip()

    if not bloco:
        continue

    try:
        resultado = con.execute(bloco)

        # Verificar se a consulta retorna dados
        if resultado.description is not None:

            colunas = [item[0] for item in resultado.description]
            linhas = resultado.fetchall()

            if linhas:
                print("\n" + "=" * 70)
                print(f"RESULTADO {i}")
                print("=" * 70)

                print(" | ".join(colunas))

                for linha in linhas:
                    print(" | ".join(str(valor) for valor in linha))

    except Exception as erro:
        print(f"\nERRO NO BLOCO {i}: {erro}")

con.close()

print("\nExecução finalizada!")
