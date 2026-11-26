// Tipos espelhando os DTOs do back-end (dto/Respostas.java e dto/AnaliseRequest.java).

export type Papel = "OPERADOR" | "GESTOR";
export type Faixa = "BAIXO" | "MEDIO" | "ALTO";
export type StatusRevisao = "PENDENTE" | "EM_ANALISE" | "CONCLUIDA";
export type Decisao = "MANTIDA" | "ALTERADA";

export interface Usuario {
  id: number;
  nome: string;
  email: string;
  papel: Papel;
  ativo: boolean;
  criadoEm: string;
}

export interface UsuarioResumo {
  id: number;
  nome: string;
}

export interface Tokens {
  accessToken: string;
  refreshToken: string;
  tipo: string;
  expiraEmSegundos: number;
  usuario: Usuario;
}

export interface Fator {
  fator: string;
  descricao: string;
  direcao: "+" | "-";
  contribuicao: number;
  texto: string;
}

export interface Predicao {
  id: number;
  registroId: number;
  usuario: UsuarioResumo;
  probabilidade: number;
  classe: number;
  faixaRisco: Faixa;
  mensagem: string;
  principaisFatores: Fator[];
  versaoModelo: string;
  criadoEm: string;
  statusRevisao?: StatusRevisao;
  revisaoId?: number;
}

export interface AnaliseEntrada {
  codigoPedido?: string;
  dataCompra: string;
  dataEstimadaEntrega: string;
  ufCliente: string;
  ufVendedor: string;
  categoriaPrincipal: string;
  qtdItens: number;
  qtdVendedores: number;
  valorProdutos: number;
  valorFrete: number;
  pesoTotalG: number;
  volumeTotalCm3: number;
  tipoPagamento: string;
  parcelas: number;
}

export interface Analise extends AnaliseEntrada {
  id: number;
  responsavel: UsuarioResumo;
  criadoEm: string;
  atualizadoEm: string;
  ultimaPredicao?: Predicao;
  historico?: Predicao[];
}

export interface Revisao {
  id: number;
  predicaoId: number;
  registroId: number;
  faixaOriginal: Faixa;
  probabilidade: number;
  solicitante: UsuarioResumo;
  motivo: string;
  status: StatusRevisao;
  revisor?: UsuarioResumo;
  decisao?: Decisao;
  faixaRevisada?: Faixa;
  justificativa?: string;
  criadoEm: string;
  prazoLimite: string;
  decididoEm?: string;
  atrasada: boolean;
}

export interface LogAuditoria {
  id: number;
  usuarioId?: number;
  email?: string;
  acao: string;
  recurso?: string;
  recursoId?: number;
  ip?: string;
  sucesso: boolean;
  detalhe?: string;
  criadoEm: string;
}

export interface Pagina<T> {
  conteudo: T[];
  pagina: number;
  tamanho: number;
  totalElementos: number;
  totalPaginas: number;
}

export interface Dashboard {
  inicio: string;
  fim: string;
  totalPredicoes: number;
  porFaixa: Record<Faixa, number>;
  percentualPorFaixa: Record<Faixa, number>;
  porUsuario: { usuarioId: number; nome: string; total: number; alto: number }[];
  evolucao: { dia: string; total: number; baixo: number; medio: number; alto: number }[];
  revisoesEmAberto: number;
  revisoesAtrasadas: number;
}

export interface CampoErro {
  campo: string;
  mensagem: string;
}

export interface ErroApi {
  timestamp: string;
  status: number;
  erro: string;
  mensagem: string;
  caminho?: string;
  campos: CampoErro[];
}

/** input_schema.json do modelo (repassado por GET /api/modelo/schema). */
export interface SchemaModelo {
  campos: Record<string, { tipo: string; obrigatorio?: boolean; valores?: string[]; min?: number; max?: number; regras?: string[] }>;
}
