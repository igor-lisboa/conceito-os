"""Add missing Portuguese entries to the catalog, and report strings still without one.

Usage: python scripts/add_translations.py
Only entries whose msgid is not already in django.po are added, so existing
translations are never overwritten. Run scripts/compile_translations.py afterwards.
"""

import re
import sys
from pathlib import Path

import polib

ROOT = Path(__file__).resolve().parent.parent
PO = ROOT / "web" / "locale" / "pt_BR" / "LC_MESSAGES" / "django.po"

NEW = {
    # Navigation
    "Reports": "Relatórios",
    "Sales": "Vendas",
    "Team": "Equipe",
    "Settings": "Configurações",
    "Audit log": "Log de auditoria",
    # Team and invitations
    "Role": "Papel",
    "All clients": "Todos os clientes",
    "None": "Nenhum",
    "Remove access": "Remover acesso",
    "Invite person": "Convidar pessoa",
    "Invitation sent.": "Convite enviado.",
    "Access removed.": "Acesso removido.",
    "Send invitation": "Enviar convite",
    "We will email a link so they can create their own password.": "Enviaremos um link para a pessoa criar a própria senha.",
    "Clients this person can see": "Clientes que esta pessoa pode ver",
    "Owners see every client, so this is only needed for other roles.": "Proprietárias veem todos os clientes; esta lista só é necessária para os demais papéis.",
    "This person is already a member of this organization.": "Esta pessoa já é membro desta organização.",
    "You cannot remove your own access.": "Você não pode remover o próprio acesso.",
    "The last owner of the organization cannot be removed.": "A última proprietária da organização não pode ser removida.",
    "This membership belongs to another organization.": "Este vínculo pertence a outra organização.",
    "You were invited to join a team on Conceito OS.": "Você foi convidado para fazer parte de uma equipe no Conceito OS.",
    "You were invited to %(org)s on Conceito OS": "Você foi convidado para %(org)s no Conceito OS",
    "Organization: %(org)s": "Organização: %(org)s",
    "Create your password with this link. It works once and expires in 24 hours:": "Crie sua senha com este link. Ele funciona uma vez e expira em 24 horas:",
    "Then sign in with your email address on the sign-in page.": "Depois, entre com seu e-mail na página de login.",
    "If you did not expect this invitation, you can ignore this email.": "Se você não esperava este convite, pode ignorar este e-mail.",
    "Too many failed attempts. Try again in 15 minutes.": "Muitas tentativas sem sucesso. Tente de novo em 15 minutos.",
    # Organization settings
    "Organization settings": "Configurações da organização",
    "Organization name": "Nome da organização",
    "Time zone": "Fuso horário",
    "Settings saved.": "Configurações salvas.",
    "Dates on screen follow this time zone. Times are stored in UTC.": "As datas na tela seguem este fuso horário. Os horários são guardados em UTC.",
    "Save": "Salvar",
    # Audit log
    "Action starts with": "Ação começa com",
    "When": "Quando",
    "Who": "Quem",
    "Action": "Ação",
    "Item": "Item",
    "Next page": "Próxima página",
    "No events match this filter.": "Nenhum evento corresponde a este filtro.",
    # Published link
    "Link to the published post": "Link da publicação",
    "Published post": "Publicação",
    # Library
    "Library": "Biblioteca",
    "Add link": "Adicionar link",
    "Add to library": "Adicionar à biblioteca",
    "No links in the library yet.": "Nenhum link na biblioteca ainda.",
    "Paste the link to the file (Drive, Dropbox or similar). The file itself stays there.": "Cole o link do arquivo (Drive, Dropbox ou similar). O arquivo continua no mesmo lugar.",
    "Save link": "Salvar link",
    "Link added to the library.": "Link adicionado à biblioteca.",
    "Kind": "Tipo",
    "Link": "Link",
    "Logo": "Logo",
    "Font": "Fonte",
    "Template": "Modelo",
    "Reference": "Referência",
    "Other": "Outro",
    # CRM
    "Leads": "Leads",
    "Proposals": "Propostas",
    "New lead": "Novo lead",
    "New proposal": "Nova proposta",
    "Lead saved.": "Lead salvo.",
    "Proposal saved.": "Proposta salva.",
    "Stage updated.": "Etapa atualizada.",
    "Status updated.": "Status atualizado.",
    "Unknown stage.": "Etapa desconhecida.",
    "Unknown status.": "Status desconhecido.",
    "Source": "Origem",
    "Contact": "Contato",
    "Next action": "Próxima ação",
    "Next action date": "Data da próxima ação",
    "Notes": "Observações",
    "Name": "Nome",
    "Status": "Status",
    "Lead": "Lead",
    "Amount (BRL)": "Valor (BRL)",
    "Save lead": "Salvar lead",
    "Save proposal": "Salvar proposta",
    "No leads here.": "Nenhum lead aqui.",
    "No proposals yet.": "Nenhuma proposta ainda.",
    "Move": "Mover",
    "Update": "Atualizar",
    "Referral": "Indicação",
    "Website": "Site",
    "Contacted": "Contatado",
    "Meeting": "Reunião",
    "Won": "Ganho",
    "Lost": "Perdido",
    "New": "Novo",
    "Draft": "Rascunho",
    "Sent": "Enviada",
    "Accepted": "Aceita",
    "Rejected": "Recusada",
    # Reports and metrics
    "Monthly report": "Relatório mensal",
    "Network": "Rede",
    "Metric": "Métrica",
    "Value": "Valor",
    "Month": "Mês",
    "Show": "Mostrar",
    "Enter a value": "Informar um valor",
    "Back to report": "Voltar ao relatório",
    "Save value": "Salvar valor",
    "Value saved.": "Valor salvo.",
    "Value updated.": "Valor atualizado.",
    "N/D": "N/D",
    "N/D means no value was entered for this month. No number is estimated.": "N/D significa que nenhum valor foi informado para este mês. Nenhum número é estimado.",
    "Use the format YYYY-MM, for example 2026-10.": "Use o formato AAAA-MM, por exemplo 2026-10.",
    "Format: YYYY-MM": "Formato: AAAA-MM",
    "Reach": "Alcance",
    "Interactions": "Interações",
    "Saves": "Salvamentos",
    "Followers": "Seguidores",
    "Views": "Visualizações",
    "Type the number as it appears in the network's insights. Entering the same month again updates the value.": "Digite o número como aparece nas métricas da rede. Informar o mesmo mês de novo atualiza o valor.",
    # Client record tabs (DLV-021, CLI-014 to CLI-017)
    "Company name": "Razão social fantasia",
    "Legal name": "Nome jurídico",
    "CNPJ": "CNPJ",
    "Address": "Endereço",
    "CEP": "CEP",
    "Client record": "Ficha do cliente",
    "General": "Geral",
    "Social networks": "Redes sociais",
    "Administrative": "Administrativo",
    "%(network)s handle": "@ de %(network)s",
    "Without spaces. The @ is optional.": "Sem espaços. O @ é opcional.",
    "Enter the handle of each checked network.": "Informe o @ de cada rede marcada.",
    "Enter the handle without spaces: letters, numbers, dots, underscores or hyphens.": "Informe o @ sem espaços: letras, números, pontos, sublinhados ou hífens.",
    "Unknown social network.": "Rede social desconhecida.",
    "Check each network the brand is on and add its handle. Passwords are never asked for or stored here.": "Marque cada rede em que a marca está e informe o @. Senhas nunca são pedidas nem guardadas aqui.",
    "Save social networks": "Salvar redes sociais",
    "Plan": "Plano",
    "Monthly fee": "Mensalidade",
    "Used by Finance later. Leave empty if there is no fee yet.": "Usada pelo Financeiro depois. Deixe em branco se ainda não há mensalidade.",
    "Start date": "Data de início",
    "Contract period (months)": "Período do contrato (meses)",
    "Due day": "Dia de vencimento",
    "Day of the month the fee is due.": "Dia do mês em que a mensalidade vence.",
    "Contract": "Contrato",
    "A link to the contract, or a short description.": "Um link para o contrato, ou uma descrição curta.",
    "Active": "Ativo",
    "Turning this off archives the client. Nothing is deleted, and it can be turned back on.": "Desligar arquiva o cliente. Nada é apagado, e ele pode ser reativado.",
    "Only the owner sees this tab.": "Só o dono vê esta aba.",
    "Save administrative": "Salvar administrativo",
    "The due day must be between 1 and 31.": "O dia de vencimento deve estar entre 1 e 31.",
    "The contract period must be at least 1 month.": "O período do contrato deve ser de pelo menos 1 mês.",
    "The monthly fee cannot be negative.": "A mensalidade não pode ser negativa.",
    "Unknown administrative field.": "Campo administrativo desconhecido.",
    # Approval section and brand X-ray (DLV-022, DLV-023, CLI-018 to CLI-024)
    "Allow approval without login": "Permitir aprovação sem login",
    "While this is on, one approval decides and the rule is fixed at one approval.": "Enquanto estiver marcado, uma aprovação decide e a regra fica fixa em uma aprovação.",
    "Approval link expires": "O link de aprovação expira",
    "Days the link is valid": "Dias de validade do link",
    "From 1 to 365 days. Default 30.": "De 1 a 365 dias. Padrão 30.",
    "Enter how many days the link is valid, from 1 to 365.": "Informe quantos dias o link vale, de 1 a 365.",
    "The approval link must be valid from 1 to 365 days.": "O link de aprovação deve valer de 1 a 365 dias.",
    "Brand X-ray": "Raio-X da marca",
    "One page per client: the brand's diagnosis, persona, competition, objective, tone of voice and action plan.": "Uma página por cliente: diagnóstico, persona, concorrência, objetivo, tom de voz e plano de ação da marca.",
    "Choose a client": "Escolha um cliente",
    "Open": "Abrir",
    "Choose a client to see its brand X-ray.": "Escolha um cliente para ver o raio-X da marca.",
    "Save brand X-ray": "Salvar raio-X da marca",
    "Brand X-ray saved.": "Raio-X da marca salvo.",
    "Diagnosis": "Diagnóstico",
    "Persona": "Persona",
    "Competition analysis": "Análise da concorrência",
    "Objective": "Objetivo",
    "Tone of voice": "Tom de voz",
    "Action plan": "Plano de ação",
    "No actions yet.": "Nenhuma ação ainda.",
    "Next stage": "Próxima etapa",
    "Delete": "Excluir",
    "New action": "Nova ação",
    "Add action": "Adicionar ação",
    "Action added.": "Ação adicionada.",
    "Action removed.": "Ação removida.",
    "Write what the action is.": "Escreva qual é a ação.",
    "The action is too long: 200 characters at most.": "A ação é longa demais: no máximo 200 caracteres.",
    "Unknown X-ray card.": "Campo do raio-X desconhecido.",
    "To do": "A fazer",
    "In progress": "Em andamento",
    "Done": "Concluído",
    # DLV-010 input masks and caption counter
    "Ex: (11) 91234-5678": "Ex: (11) 91234-5678",
    "Ex: 12.345.678/0001-90": "Ex: 12.345.678/0001-90",
    "Ex: 01234-567": "Ex: 01234-567",
    "Ex: 1.500,00": "Ex: 1.500,00",
    "Monthly fee (R$)": "Mensalidade (R$)",
    "Enter an amount such as 1.500,00.": "Informe um valor, como 1.500,00.",
    "Enter an amount of 0 or more.": "Informe um valor igual ou maior que zero.",
    "Enter an amount with at most 10 digits before the decimal point.": "Informe um valor com no máximo 10 dígitos antes da vírgula.",
    "1 character": "1 caractere",
    "__COUNT__ characters": "__COUNT__ caracteres",
    "1 piece": "1 peça",
    "No one yet": "Ninguém ainda",
    "List view": "Visão em lista",
    # DLV-031 board column settings
    "Board columns": "Colunas do quadro",
    "Only the owner changes these. Every change is recorded.": "Só a proprietária altera isto. Cada mudança é registrada.",
    "Back to the board": "Voltar ao quadro",
    "Columns": "Colunas",
    "Rule columns (Client approval, Adjustment, Approved, Scheduled) can be renamed and moved, not removed. Publicado cannot be changed.": "As colunas de regra (Aprovação do cliente, Ajuste, Aprovado, Programado) podem ser renomeadas e movidas, mas não removidas. Publicado não pode ser alterado.",
    "Column": "Coluna",
    "Cards": "Cards",
    "Change": "Alterar",
    "Column name": "Nome da coluna",
    "Rename": "Renomear",
    "Move up": "Subir",
    "Move down": "Descer",
    "Remove": "Remover",
    "Add a column": "Adicionar uma coluna",
    "A new column is a work column and goes at the end of the work columns.": "Uma nova coluna é de trabalho e fica no fim das colunas de trabalho.",
    "Add column": "Adicionar coluna",
    "Restore standard columns": "Restaurar colunas padrão",
    "Brings back the standard columns that were removed, in their standard order. Your own columns stay.": "Traz de volta as colunas padrão que foram removidas, na ordem padrão. Suas colunas próprias permanecem.",
    "Removed columns": "Colunas removidas",
    "No removed columns.": "Nenhuma coluna removida.",
    "Board updated.": "Quadro atualizado.",
    "Work": "Trabalho",
    "Client approval": "Aprovação do cliente",
    "Adjustment": "Ajuste",
    "Approved": "Aprovado",
    "Scheduled": "Programado",
    "Published": "Publicado",
    "A column needs a name.": "Uma coluna precisa de um nome.",
    "A column name can have at most 40 characters.": "O nome da coluna pode ter no máximo 40 caracteres.",
    "Publicado cannot be changed.": "Publicado não pode ser alterado.",
    "Publicado cannot be moved.": "Publicado não pode ser movido.",
    "Publicado stays last.": "Publicado fica sempre por último.",
    "Only work columns can be removed.": "Só colunas de trabalho podem ser removidas.",
    "At least one work column must remain.": "Deve restar pelo menos uma coluna de trabalho.",
    "Column not found.": "Coluna não encontrada.",
    "%(count)s pieces": "%(count)s peças",
}


NEW_PHASE1_FINAL = {
    "Install an authenticator app on your phone (Google Authenticator, Microsoft Authenticator or similar).": "Instale um aplicativo autenticador no seu celular (Google Authenticator, Microsoft Authenticator ou similar).",
    "Add an account with this key, or open the link below on the phone:": "Adicione uma conta com esta chave, ou abra o link abaixo no celular:",
    "Type the 6-digit code the app shows now:": "Digite o cÃ³digo de 6 dÃ­gitos que o aplicativo mostra agora:",
    "Add comment": "Adicionar comentÃ¡rio",
    "Agenda": "Agenda",
    "Alerts": "Avisos",
    "Board": "Quadro",
    "Calendar": "CalendÃ¡rio",
    "Comments": "ComentÃ¡rios",
    "Confirm": "Confirmar",
    "Copy": "CÃ³pia",
    "copy": "cÃ³pia",
    "Due": "Vence",
    "Duplicate as a new draft": "Duplicar como novo rascunho",
    "Empty": "Vazio",
    "Enter your code": "Digite seu cÃ³digo",
    "Files": "Arquivos",
    "For questions about your content, write to": "Para dÃºvidas sobre o seu conteÃºdo, escreva para",
    "Main": "Principal",
    "Mark as done": "Marcar como concluÃ­da",
    "Months": "Meses",
    "Move a piece with its buttons on the piece page. Each change is recorded.": "Mova uma peÃ§a pelos botÃµes da prÃ³pria pÃ¡gina da peÃ§a. Cada mudanÃ§a fica registrada.",
    "New task": "Nova tarefa",
    "Next": "PrÃ³ximo",
    "No brands available for you yet.": "Nenhuma marca disponÃ­vel para vocÃª ainda.",
    "No comments yet.": "Nenhum comentÃ¡rio ainda.",
    "No files shared with you yet.": "Nenhum arquivo compartilhado com vocÃª ainda.",
    "No tasks yet.": "Nenhuma tarefa ainda.",
    "Nothing scheduled this month.": "Nada agendado neste mÃªs.",
    "Nothing scheduled yet.": "Nada agendado ainda.",
    "Open in my authenticator app": "Abrir no meu aplicativo autenticador",
    "Previous": "Anterior",
    "Production board": "Quadro de produÃ§Ã£o",
    "Reopen": "Reabrir",
    "Results": "Resultados",
    "Save task": "Salvar tarefa",
    "Scheduled content, month view": "ConteÃºdo agendado, visÃ£o do mÃªs",
    "Security": "SeguranÃ§a",
    "Send comment": "Enviar comentÃ¡rio",
    "Show everyone's tasks": "Mostrar as tarefas de todos",
    "Show my tasks": "Mostrar minhas tarefas",
    "Skip to content": "Pular para o conteÃºdo",
    "Tasks": "Tarefas",
    "Turn on": "Ativar",
    "Two-step sign-in": "VerificaÃ§Ã£o em duas etapas",
    "Two-step sign-in is on. You will be asked for a code from your app after your password.": "A verificaÃ§Ã£o em duas etapas estÃ¡ ativa. Depois da senha, vocÃª vai precisar de um cÃ³digo do seu aplicativo.",
    "Write a comment (mention someone with @email)": "Escreva um comentÃ¡rio (mencione alguÃ©m com @e-mail)",
    "Write a comment for the team": "Escreva um comentÃ¡rio para a equipe",
    "Task": "Tarefa",
    "Due date": "Data limite",
    "Code from your app": "CÃ³digo do seu aplicativo",
    "Mon": "Seg", "Tue": "Ter", "Wed": "Qua", "Thu": "Qui", "Fri": "Sex", "Sat": "SÃ¡b", "Sun": "Dom",
    "Write a comment of up to 2000 characters.": "Escreva um comentÃ¡rio de atÃ© 2000 caracteres.",
    "Comment added.": "ComentÃ¡rio adicionado.",
    "Comment sent.": "ComentÃ¡rio enviado.",
    "Copy created as a draft.": "CÃ³pia criada como rascunho.",
    "Task added.": "Tarefa adicionada.",
    "Two-step sign-in is on for your account.": "A verificaÃ§Ã£o em duas etapas estÃ¡ ativa na sua conta.",
    "That code is not right. Check the time on your phone and try again.": "Este cÃ³digo nÃ£o estÃ¡ certo. Confira a hora do seu celular e tente de novo.",
    "That code is not right.": "Este cÃ³digo nÃ£o estÃ¡ certo.",
}
NEW.update(NEW_PHASE1_FINAL)
NEW.update({
    "1. Install an authenticator app on your phone (Google Authenticator, Microsoft Authenticator or similar).": "1. Instale um aplicativo autenticador no seu celular (Google Authenticator, Microsoft Authenticator ou similar).",
    "2. Add an account with this key, or open the link below on the phone:": "2. Adicione uma conta com esta chave, ou abra o link abaixo no celular:",
    "3. Type the 6-digit code the app shows now:": "3. Digite o código de 6 dígitos que o aplicativo mostra agora:",
})


NEW.update({
    # Client contact, approval rule and organization creation (CLI-010, CLI-012, PRO-022, AUTH-029)
    "A planned date can be changed while the piece is still being prepared. Pieces waiting for the client, and scheduled pieces, keep their date.": "A data prevista pode ser alterada enquanto a peça ainda está em preparação. Peças aguardando o cliente e peças agendadas mantêm a data.",
    "Add a person": "Adicionar uma pessoa",
    "Contact email": "E-mail de contato",
    "Create a company": "Criar uma empresa",
    "Create company": "Criar empresa",
    "Creates the company and invites its first owner. The owner then manages the company's own team. You do not join the company, so you cannot see its data.": "Cria a empresa e convida a primeira proprietária. Depois, ela gerencia a própria equipe. Você não entra na empresa, então não vê os dados dela.",
    "No contact email yet.": "Ainda sem e-mail de contato.",
    "No one can approve this client's content yet.": "Ninguém pode aprovar o conteúdo deste cliente ainda.",
    "People who approve": "Pessoas que aprovam",
    "The people of this client who can approve or ask for changes to its content. They sign in to the client portal.": "As pessoas deste cliente que podem aprovar ou pedir alterações no conteúdo. Elas entram no portal do cliente.",
    "Who must approve:": "Quem deve aprovar:",
    "You already approved this version.": "Você já aprovou esta versão.",
})


NEW.update({
    # Forms and rule labels (clients, company creation)
    "Company name": "Nome da empresa",
    "Owner's name": "Nome da proprietária",
    "Owner's email": "E-mail da proprietária",
    "The owner gets an invitation to set a password. If this email already has an account, it is added to the company.": "A proprietária recebe um convite para definir a senha. Se este e-mail já tiver conta, ela é adicionada à empresa.",
    "Company created. Its owner has been invited by email.": "Empresa criada. A proprietária foi convidada por e-mail.",
    "Applies when client approval is required.": "Vale quando a aprovação do cliente é exigida.",
    "Enter how many people must approve.": "Informe quantas pessoas devem aprovar.",
    "Choose how many people must approve.": "Escolha quantas pessoas devem aprovar.",
    "The minimum number of approvals must be between 1 and 50.": "O número mínimo de aprovações deve estar entre 1 e 50.",
    "How many people, at least": "Quantas pessoas, no mínimo",
    "The brand's own address. The people who approve are added on the client page.": "O endereço próprio da marca. As pessoas que aprovam são adicionadas na página do cliente.",
    "Who must approve": "Quem deve aprovar",
    "Any one person": "Basta uma pessoa",
    "Every person with access": "Todas as pessoas com acesso",
    "At least a set number": "Um número mínimo definido",
    "%(approved)s of %(needed)s approvals so far for this version.": "%(approved)s de %(needed)s aprovações até agora para esta versão.",
    "Client approvals: %(approved)s of %(needed)s so far for this version.": "Aprovações do cliente: %(approved)s de %(needed)s até agora nesta versão.",
})


NEW.update({
    # Approval rule limits and the client's contact check (PRO-022, CLI-010)
    "Add at least one person who can approve this client's content before sending it for approval.": "Inclua pelo menos uma pessoa que possa aprovar o conteúdo deste cliente antes de enviá-lo para aprovação.",
    "The number cannot be negative.": "O número não pode ser negativo.",
    "The number cannot be more than the people with access to this client.": "O número não pode ser maior que o de pessoas com acesso a este cliente.",
    "0 means client approval is not required. The most is the number of people with access to this client.": "0 significa que a aprovação do cliente não é necessária. O máximo é o número de pessoas com acesso a este cliente.",
    "Not required": "Não necessária",
    "{approved} of {needed} approvals so far for “{title}” from {client}. Please approve it if you agree.": "{approved} de {needed} aprovações até agora para “{title}” de {client}. Aprove se estiver de acordo.",
})


def existing_msgids(catalog):
    return {entry.msgid for entry in catalog}


def add_missing(catalog):
    have = existing_msgids(catalog)
    added = 0
    for msgid, msgstr in NEW.items():
        if msgid not in have:
            catalog.append(polib.POEntry(msgid=msgid, msgstr=msgstr))
            added += 1
    return added


# Profile, time zones and birthdays (D-76, D-86, D-89, AUTH-037 to AUTH-047)
NEW.update({
    "Your profile in this company": "Seu perfil nesta empresa",
    "Job title, birthday, phone and notes. The birthday is only the day and month.": "Cargo, aniversário, telefone e observações. O aniversário é só dia e mês.",
    "Job title": "Cargo",
    "Job title (other)": "Cargo (outro)",
    "Not set": "Não definido",
    "Director": "Diretor",
    "Operations head": "Head de operações",
    "Content head": "Head de conteúdo",
    "Customer service": "Atendimento",
    "Customer service assistant": "Assistente de atendimento",
    "Social media": "Social media",
    "Content planning": "Planejamento de conteúdo",
    "Designer": "Designer",
    "Videomaker": "Videomaker",
    "Video editor": "Editor de vídeos",
    "Photographer": "Fotógrafo",
    "Audiovisual producer": "Produtor audiovisual",
    "Other": "Outro",
    "Type the job title, or pick one from the list.": "Digite o cargo ou escolha um da lista.",
    "Birthday: day": "Aniversário: dia",
    "Birthday: month": "Aniversário: mês",
    "Enter both the day and the month, or leave both empty.": "Informe o dia e o mês, ou deixe os dois vazios.",
    "That day does not exist in that month.": "Esse dia não existe nesse mês.",
    "Responsibilities": "Responsabilidades",
    "Phone": "Telefone",
    "Profile saved.": "Perfil salvo.",
    "Time zone": "Fuso horário",
    "Use the company's time zone": "Usar o fuso horário da empresa",
    "Dates and times are shown in this zone. Leave it empty to use the company's zone.": "Datas e horários aparecem neste fuso. Deixe vazio para usar o fuso da empresa.",
    "São Paulo, Rio, Belo Horizonte (Brasília)": "São Paulo, Rio, Belo Horizonte (Brasília)",
    "Fortaleza, Salvador, Recife": "Fortaleza, Salvador, Recife",
    "Fernando de Noronha": "Fernando de Noronha",
    "Birthday today": "Aniversário hoje",
    "Happy birthday!": "Feliz aniversário!",
    "Stop for today": "Parar por hoje",
    "Differences are marked in the Status column.": "As diferenças aparecem na coluna Status.",
    "Search time zones": "Buscar fusos horários",
    "Type a city or a country, e.g. Lisbon": "Digite uma cidade ou um país, ex.: Lisboa",
    "%(count)d time zones shown": "%(count)d fusos horários exibidos",
    "Your browser is set to %(zone)s.": "Seu navegador está em %(zone)s.",
    "Use this zone": "Usar este fuso",
    "Profile": "Perfil",
    # Activation (D-80, G-26, AUTH-032 to AUTH-036)
    "Set your password": "Defina sua senha",
    "Choose a password for your account. Only you know it.": "Escolha uma senha para sua conta. Só você a conhece.",
    "Save password": "Salvar senha",
    "This link is no longer valid": "Este link não é mais válido",
    "The link has expired or was already used. Ask the person who invited you to send a new one.": "O link expirou ou já foi usado. Peça a quem convidou você que envie um novo.",
    "Go to sign-in": "Ir para o login",
    "Waiting for activation": "Aguardando ativação",
    "Resend activation email": "Reenviar e-mail de ativação",
    "Activation email sent.": "E-mail de ativação enviado.",
    "Your password is set. Sign in with your email.": "Sua senha foi definida. Entre com seu e-mail.",
    "Create your password with this link. It works once and expires in 7 days:": "Crie sua senha com este link. Ele funciona uma vez e expira em 7 dias:",
    "This person has already set a password.": "Esta pessoa já definiu uma senha.",
    # Client list (DLV-020, CLI-009, CLI-013)
    "Counters": "Contadores",
    "total": "total",
    "active": "ativos",
    "inactive": "inativos",
    "Search clients": "Buscar clientes",
    "Search by client, contact or niche": "Busque por cliente, contato ou nicho",
    "Search": "Buscar",
    "Clear filters": "Limpar filtros",
    "Show": "Mostrar",
    "All": "Todos",
    "Active": "Ativos",
    "Inactive": "Inativos",
    "Logo of %(name)s": "Logo de %(name)s",
    "Approval required": "Aprovação obrigatória",
    "Approval not required": "Aprovação não obrigatória",
    "No clients match these filters.": "Nenhum cliente corresponde a estes filtros.",
    "Contact person": "Pessoa de contato",
    "Niche": "Nicho",
    "Logo link": "Link do logo",
    "A link to the logo image. The logo file itself is not uploaded here.": "Link para a imagem do logo. O arquivo do logo não é enviado aqui.",
    # Support button and role legend (D-66, D-77, AUTH-042, PRM-011)
    "Support on WhatsApp": "Suporte pelo WhatsApp",
    "opens in a new tab": "abre em uma nova aba",
    "Roles": "Papéis",
    "everything in the company, including finance, team and settings.": "tudo da empresa, incluindo financeiro, equipe e configurações.",
    "the clients they are given; sends posts to the client and approves internally.": "os clientes que recebem; envia posts ao cliente e aprova internamente.",
    "creates and edits posts for the clients they are given.": "cria e edita posts dos clientes que recebe.",
    "only the posts and tasks assigned to them.": "só os posts e tarefas atribuídos a elas.",
    "their own brand's posts, approvals, chats and reports.": "posts, aprovações, chats e relatórios da própria marca.",
})


def strings_in_templates():
    found = set()
    for path in (ROOT / "web" / "templates").rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        found.update(re.findall(r'\{%\s*trans\s+"([^"]+)"', text))
        found.update(re.findall(r"\{%\s*trans\s+'([^']+)'", text))
    return found


def main():
    catalog = polib.pofile(str(PO))
    added = add_missing(catalog)
    if added:
        # Save only when something changed, so the .mo file is not left older than the .po.
        catalog.save(str(PO))
    print(f"added {added} entries")

    have = existing_msgids(catalog)
    missing = sorted(s for s in strings_in_templates() if s not in have)
    if missing:
        print("template strings without a catalog entry:")
        for msgid in missing:
            print("  ", msgid)
        return 1
    print("every template string has a catalog entry")
    return 0


if __name__ == "__main__":
    sys.exit(main())

