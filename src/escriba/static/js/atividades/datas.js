// Contas de data da tela de atividade (ADR 0071). Datas como "AAAA-MM-DD".

function emUtc(dia) {
  const [ano, mes, d] = dia.split("-").map(Number);
  return Date.UTC(ano, mes - 1, d);
}

export function somarDias(dia, dias) {
  return new Date(emUtc(dia) + dias * 86_400_000).toISOString().slice(0, 10);
}

export function diasEntre(inicio, fim) {
  return Math.round((emUtc(fim) - emUtc(inicio)) / 86_400_000);
}

/** O dia de hoje no relógio do aparelho. */
export function hoje(agora = new Date()) {
  const dois = (n) => String(n).padStart(2, "0");
  return `${agora.getFullYear()}-${dois(agora.getMonth() + 1)}-${dois(agora.getDate())}`;
}

/** Nome do mês, número do dia e dia da semana, para a folhinha. */
export function partesDoDia(dia, localidade = "pt-BR") {
  const data = new Date(emUtc(dia));
  const formatar = (opcoes) => data.toLocaleDateString(localidade, { ...opcoes, timeZone: "UTC" });
  return {
    mes: formatar({ month: "long" }),
    dia: String(data.getUTCDate()),
    semana: formatar({ weekday: "long" }),
    porExtenso: formatar({ weekday: "long", day: "numeric", month: "long" }),
    curto: formatar({ day: "2-digit", month: "2-digit" }),
  };
}

export function preencher(modelo, valores) {
  return modelo.replace(/\{(\w+)\}/g, (_, chave) => valores[chave] ?? "");
}
