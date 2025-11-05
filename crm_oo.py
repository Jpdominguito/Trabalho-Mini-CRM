from datetime import date
from pathlib import Path
import json
import csv
from abc import ABC, abstractmethod



class Lead:
    """Representa um Lead no sistema CRM."""
    
    STAGES = ["novo", "contato", "qualificado", "proposta", "fechado"]

    def __init__(self, name: str, company: str, email: str, stage: str = "novo", created: str = None):
        self.name = name.strip()
        self.company = company.strip()
        self.email = email.strip()
        self.stage = stage.lower()
        self.created = created if created else date.today().isoformat()
        
        if self.stage not in self.STAGES:
            raise ValueError(f"Estágio inválido: {stage}. Estágios permitidos: {', '.join(self.STAGES)}")

    def to_dict(self) -> dict:
        """Retorna a representação do Lead como um dicionário."""
        return {
            "name": self.name,
            "company": self.company,
            "email": self.email,
            "stage": self.stage,
            "created": self.created,
        }

    @classmethod
    def from_dict(cls, data: dict):
        """Cria uma instância de Lead a partir de um dicionário."""
        return cls(**data)

    def __str__(self):
        return f"Lead(Nome: {self.name}, Empresa: {self.company}, E-mail: {self.email}, Estágio: {self.stage})"

    def __repr__(self):
        return f"Lead(name='{self.name}', company='{self.company}', email='{self.email}', stage='{self.stage}')"


class LeadRepository(ABC):
    """Classe Abstrata para Repositórios de Leads (Polimorfismo)."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.data_dir.mkdir(exist_ok=True)

    @abstractmethod
    def _load(self) -> list[Lead]:
        """Carrega todos os leads do repositório."""
        pass

    @abstractmethod
    def _save(self, leads: list[Lead]):
        """Salva a lista de leads no repositório."""
        pass

    def read_leads(self) -> list[Lead]:
        """Lê e retorna todos os leads."""
        return self._load()

    def create_lead(self, lead: Lead):
        """Adiciona um novo lead ao repositório."""
        leads = self._load()
        leads.append(lead)
        self._save(leads)

    def search_leads(self, query: str) -> list[tuple[int, Lead]]:
        """Busca leads por nome, empresa ou e-mail (Polimorfismo de Comportamento)."""
        q = query.strip().lower()
        if not q:
            return []
        
        leads = self.read_leads()
        results = []
        for i, lead in enumerate(leads):
            blob = f"{lead.name} {lead.company} {lead.email}".lower()
            if q in blob:
                results.append((i, lead))
        return results

class JsonLeadRepository(LeadRepository):
    """Repositório de Leads que usa um arquivo JSON para persistência (Herança)."""

    def __init__(self, data_dir: Path, db_filename: str = "leads.json"):
        super().__init__(data_dir)
        self.db_path = self.data_dir / db_filename

    def _load(self) -> list[Lead]:
        if not self.db_path.exists():
            return []
        try:
            data = json.loads(self.db_path.read_text(encoding="utf-8"))
            # Converte dicionários de volta para objetos Lead (Polimorfismo de Tipo)
            return [Lead.from_dict(d) for d in data]
        except json.JSONDecodeError:
            return []

    def _save(self, leads: list[Lead]):
        # Converte objetos Lead para dicionários antes de salvar
        data = [lead.to_dict() for lead in leads]
        self.db_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def export_csv(self, path: Path = None) -> Path | None:
        """Exporta os leads para CSV. Retorna o caminho do arquivo."""
        path = path if path else (self.data_dir / "leads.csv")
        leads = self.read_leads()
        
        if not leads:
            # Cria o arquivo CSV vazio com cabeçalho se não houver leads
            fieldnames = ["name", "company", "email", "stage", "created"]
            with path.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fieldnames)
                w.writeheader()
            return path

        try:
            with path.open("w", newline="", encoding="utf-8") as f:
                # Usa o dicionário do primeiro lead para definir os nomes dos campos
                fieldnames = leads[0].to_dict().keys()
                w = csv.DictWriter(f, fieldnames=fieldnames)
                w.writeheader()
                for lead in leads:
                    w.writerow(lead.to_dict())
            return path
        except PermissionError:
            return None


class MiniCRMApp:
    """Gerencia a interface de usuário e a lógica de aplicação."""

    def __init__(self, repository: LeadRepository):
        self.repo = repository

    def _print_menu(self):
        print("\nMini CRM de Leads - Orientação a Objetos")
        print("[1] Adicionar lead")
        print("[2] Listar leads")
        print("[3] Buscar (nome/empresa/e-mail)")
        print("[4] Exportar CSV")
        print("[0] Sair")

    def _add_lead(self):
        name = input("Nome: ").strip()
        company = input("Empresa: ").strip()
        email = input("E-mail: ").strip()
        
        if not name or not email or "@" not in email:
            print("Nome e e-mail válido são obrigatórios.")
            return

        try:
            new_lead = Lead(name, company, email)
            self.repo.create_lead(new_lead)
            print("✔ Lead adicionado!")
        except ValueError as e:
            print(f"Erro ao adicionar lead: {e}")

    def _list_leads(self):
        leads = self.repo.read_leads()
        if not leads:
            print("Nenhum lead ainda.")
            return
        
        print("\n# | Nome                 | Empresa            | E-mail")
        print("--+----------------------+-------------------+-----------------------")
        for i, lead in enumerate(leads):
            print(f"{i:02d}| {lead.name:<20} | {lead.company:<17} | {lead.email:<21}")

    def _search_flow(self):
        q = input("Buscar por: ").strip()
        results = self.repo.search_leads(q)
        
        if not results:
            print("Nada encontrado.")
            return
        
        print("\n# | Nome                 | Empresa            | E-mail")
        print("--+----------------------+-------------------+-----------------------")
        for i, lead in results:
            print(f"{i:02d}| {lead.name:<20} | {lead.company:<17} | {lead.email:<21}")

    def _export_leads(self):
        # O método export_csv é específico do JsonLeadRepository, 
        # então precisamos verificar se o repositório atual o suporta.
        if not hasattr(self.repo, 'export_csv'):
            print("O repositório atual não suporta exportação para CSV.")
            return

        path = self.repo.export_csv()
        if path is None:
            print("Não consegui escrever o CSV. Feche o arquivo se estiver aberto e tente novamente.")
        else:
            print(f"✔ Exportado para: {path}")

    def main(self):
        while True:
            self._print_menu()
            op = input("Escolha: ").strip()
            
            if op == "1":
                self._add_lead()
            elif op == "2":
                self._list_leads()
            elif op == "3":
                self._search_flow()
            elif op == "4":
                self._export_leads()
            elif op == "0":
                print("Até mais!")
                break
            else:
                print("Opção inválida.")


if __name__ == "__main__":
    # Define o diretório de dados
    DATA_DIR = Path(__file__).resolve().parent / "data_oo"
    
    # Instancia o repositório (Polimorfismo de Tipo: a aplicação usa LeadRepository, 
    # mas a instância real é JsonLeadRepository)
    repo_instance = JsonLeadRepository(DATA_DIR)
    
    # Instancia e executa a aplicação
    app = MiniCRMApp(repo_instance)
    app.main()
