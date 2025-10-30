# SGHSS - Sistema de Gestão Hospitalar e de Serviços de Saúde

Sistema completo desenvolvido em Python/Flask para gestão hospitalar, atendendo aos requisitos de telemedicina, segurança e compliance LGPD.

## 🏥 Funcionalidades Implementadas

### ✅ Requisitos Funcionais
- **Cadastro e Atendimento de Pacientes**: Consultas, exames, prontuários, telemedicina
- **Gestão de Profissionais de Saúde**: Médicos, enfermeiros, técnicos, agendas, prescrições
- **Administração Hospitalar**: Relatórios financeiros, gestão de usuários
- **Telemedicina**: Atendimentos online, prescrições digitais, marcação de consultas
- **Segurança e Compliance**: Controle de acesso, LGPD, registros de auditoria

### ✅ Requisitos Não Funcionais
- **Escalabilidade**: Suporte a múltiplas unidades hospitalares
- **Desempenho**: Tempo de resposta otimizado
- **Acessibilidade**: API RESTful com documentação completa
- **Disponibilidade**: Sistema robusto com logs e auditoria

## 🚀 Instalação e Execução

### Pré-requisitos
- Python 3.8+
- pip (gerenciador de pacotes Python)

### 1. Instalar Dependências
```bash
pip install -r requirements.txt
```

### 2. Inicializar Banco de Dados
```bash
python init_db.py
```
Escolha a opção 2 para criar tabelas + dados de exemplo.

### 3. Executar o Servidor
```bash
python app.py
```

O servidor estará disponível em: `http://localhost:5000`

## 📋 Credenciais de Teste

Após executar `init_db.py` com dados de exemplo:

- **👨‍💼 Admin**: admin@vidaplus.com / admin123
- **👤 Paciente**: paciente@teste.com / paciente123
- **👨‍⚕️ Médico**: medico@teste.com / medico123

## 🔧 Estrutura do Projeto

```
Projeto Final - BackEnd/
├── app/
│   ├── models/
│   │   ├── __init__.py
│   │   └── database.py          # Modelos do banco de dados
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── auth.py             # Autenticação e autorização
│   │   ├── patients.py         # Gestão de pacientes
│   │   ├── professionals.py    # Gestão de profissionais
│   │   ├── appointments.py     # Sistema de agendamento
│   │   ├── telemedicine.py     # Funcionalidades de telemedicina
│   │   ├── admin.py            # Endpoints administrativos
│   │   └── security.py         # Segurança e LGPD
│   └── __init__.py
├── instance/
│   └── hospital.db             # Banco de dados SQLite
├── app.py                      # Aplicação principal
├── init_db.py                  # Script de inicialização
├── requirements.txt            # Dependências
├── README.md                   # Este arquivo
├── DOCUMENTACAO_COMPLETA_SGHSS.md  # Documentação completa
├── SGHSS_CRUD_Collection_Final.json # Coleção Postman para testes
└── Bruno Ferreira Scarton.docx # Documentação do projeto
```

## 📚 Documentação da API

Consulte os seguintes arquivos para documentação completa:
- **`DOCUMENTACAO_COMPLETA_SGHSS.md`**: Documentação técnica completa do sistema
- **`SGHSS_CRUD_Collection_Final.json`**: Coleção do Postman com todos os endpoints para teste
- **`Bruno Ferreira Scarton.docx`**: Documentação do projeto acadêmico

### Informações disponíveis:
- Lista completa de endpoints
- Exemplos de requisições e respostas
- Fluxo de teste recomendado
- Códigos de status HTTP
- Casos de uso implementados

## 🔐 Segurança Implementada

### Autenticação e Autorização
- JWT (JSON Web Tokens) para autenticação
- Controle de acesso baseado em roles (paciente, profissional, admin)
- Criptografia de senhas com bcrypt

### Compliance LGPD
- **Direito de Acesso**: Exportação de dados do usuário
- **Direito ao Esquecimento**: Exclusão/anonymização de dados
- **Portabilidade**: Exportação em formato estruturado
- **Auditoria**: Logs completos de todas as operações

### Criptografia
- Criptografia de dados sensíveis com Fernet
- Hash seguro para auditoria
- Tokens seguros para sessões

## 🧪 Testando com Postman

1. Importe a coleção do arquivo `SGHSS_CRUD_Collection_Final.json` no Postman
2. Configure as variáveis de ambiente:
   - `base_url`: http://localhost:5000/api
   - `token`: {{access_token}}
3. Execute o fluxo de teste recomendado
4. Use as credenciais de teste fornecidas acima

## 📊 Funcionalidades por Módulo

### Autenticação (`/api/auth`)
- Registro de usuários (pacientes, profissionais, admin)
- Login com JWT
- Alteração de senha
- Obtenção de perfil

### Pacientes (`/api/patients`)
- CRUD de pacientes
- Histórico médico completo
- Notificações e lembretes
- Busca avançada

### Profissionais (`/api/professionals`)
- CRUD de profissionais
- Gestão de agenda
- Consultas e pacientes atendidos
- Especialidades e tipos

### Consultas (`/api/appointments`)
- Agendamento inteligente
- Verificação de disponibilidade
- Cancelamento e reagendamento
- Consultas presenciais e telemedicina

### Telemedicina (`/api/telemedicine`)
- Início e fim de teleconsultas
- Prontuários digitais
- Prescrições eletrônicas
- Estatísticas de uso

### Administração (`/api/admin`)
- Dashboard com métricas
- Relatórios financeiros e operacionais
- Gestão de usuários e profissionais
- Logs de auditoria

### Segurança (`/api/security`)
- Funcionalidades LGPD completas
- Criptografia de dados
- Logs de segurança
- Verificação de compliance

## 🎯 Casos de Uso Implementados

1. **Paciente agenda consulta** → Sistema verifica disponibilidade → Confirma agendamento
2. **Profissional realiza teleconsulta** → Sistema gera link seguro → Registra prontuário
3. **Admin gera relatório** → Sistema coleta dados → Apresenta métricas
4. **Usuário solicita dados LGPD** → Sistema exporta informações → Entrega formato portável

## 🔍 Monitoramento e Logs

- Logs de auditoria para todas as operações
- Rastreamento de IP e User-Agent
- Logs de segurança para eventos críticos
- Métricas de uso e performance

## 📈 Escalabilidade

- Arquitetura modular com blueprints
- Separação de responsabilidades
- Banco de dados relacional otimizado
- API RESTful para integração

## 🛡️ Conformidade LGPD

- ✅ Direito de acesso aos dados
- ✅ Direito ao esquecimento
- ✅ Portabilidade de dados
- ✅ Registro de auditoria
- ✅ Criptografia de dados sensíveis
- ✅ Controle de acesso granular

## 📞 Suporte

Para dúvidas ou problemas:
1. Consulte a documentação completa em `DOCUMENTACAO_COMPLETA_SGHSS.md`
2. Use a coleção do Postman `SGHSS_CRUD_Collection_Final.json` para testes
3. Verifique os logs de auditoria no sistema
4. Execute os testes com dados de exemplo usando `init_db.py`

## 📁 Arquivos do Projeto

- **`app.py`**: Aplicação Flask principal
- **`init_db.py`**: Script para inicializar o banco de dados
- **`requirements.txt`**: Dependências Python necessárias
- **`instance/hospital.db`**: Banco de dados SQLite
- **`DOCUMENTACAO_COMPLETA_SGHSS.md`**: Documentação técnica completa
- **`SGHSS_CRUD_Collection_Final.json`**: Coleção Postman para testes
- **`Bruno Ferreira Scarton.docx`**: Documentação acadêmica do projeto

---

**Desenvolvido com ❤️ para a VidaPlus - Sistema de Gestão Hospitalar e de Serviços de Saúde**
