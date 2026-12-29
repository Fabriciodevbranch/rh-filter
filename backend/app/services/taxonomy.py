"""Broad multi-domain skill & synonym taxonomy (EN / PT / ES), seniority, domain & salary parsers."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

# Canonical skill -> (category, aliases)
SKILL_TAXONOMY: dict[str, tuple[str, list[str]]] = {
    # Engineering & Backend
    "Python": ("engineering", ["python", "python3", "py"]),
    "TypeScript": ("engineering", ["typescript", "ts"]),
    "JavaScript": ("engineering", ["javascript", "js", "ecmascript", "es6"]),
    "React": ("engineering", ["react", "reactjs", "react.js"]),
    "Next.js": ("engineering", ["next.js", "nextjs"]),
    "Vue.js": ("engineering", ["vue", "vue.js", "vuejs", "nuxt", "nuxt.js"]),
    "Angular": ("engineering", ["angular", "angularjs"]),
    "Node.js": ("engineering", ["node.js", "nodejs", "express.js", "nestjs", "nest.js"]),
    "FastAPI": ("engineering", ["fastapi"]),
    "Django": ("engineering", ["django", "drf", "django rest framework"]),
    "Flask": ("engineering", ["flask"]),
    "Go": ("engineering", ["golang", "go lang"]),
    "Rust": ("engineering", ["rust", "rustlang"]),
    "Java": ("engineering", ["java", "jvm"]),
    "Spring Boot": ("engineering", ["spring boot", "springboot", "spring framework"]),
    "C#": ("engineering", ["c#", "csharp"]),
    ".NET": ("engineering", [".net", "dotnet", "asp.net", "asp.net core"]),
    "Ruby": ("engineering", ["ruby", "ruby on rails", "rails", "ror"]),
    "PHP": ("engineering", ["php", "laravel", "symfony"]),
    "Elixir": ("engineering", ["elixir", "phoenix"]),
    "C++": ("engineering", ["c++", "cpp"]),
    "Kotlin": ("engineering", ["kotlin"]),
    "Swift": ("engineering", ["swift", "swiftui", "ios"]),
    "Flutter": ("engineering", ["flutter", "dart"]),
    "React Native": ("engineering", ["react native"]),
    "Android": ("engineering", ["android", "jetpack compose"]),
    "HTML/CSS": ("engineering", ["html", "html5", "css", "css3", "tailwind", "tailwindcss", "sass", "scss"]),
    "GraphQL": ("engineering", ["graphql", "apollo"]),
    "REST API": ("engineering", ["rest api", "restful", "openapi", "swagger", "apis"]),
    "Microservices": ("engineering", ["microservices", "microsservicos", "microsserviços", "distributed systems"]),
    # Databases & Messaging
    "PostgreSQL": ("engineering", ["postgresql", "postgres", "psql"]),
    "MySQL": ("engineering", ["mysql", "mariadb"]),
    "MongoDB": ("engineering", ["mongodb", "mongo"]),
    "Redis": ("engineering", ["redis"]),
    "Elasticsearch": ("engineering", ["elasticsearch", "opensearch"]),
    "Kafka": ("engineering", ["kafka", "apache kafka"]),
    "RabbitMQ": ("engineering", ["rabbitmq"]),
    "SQL": ("data", ["sql", "t-sql", "pl/sql"]),
    # DevOps & Cloud
    "Docker": ("engineering", ["docker", "docker compose", "containers"]),
    "Kubernetes": ("engineering", ["kubernetes", "k8s", "helm"]),
    "AWS": ("engineering", ["aws", "amazon web services", "ec2", "s3", "lambda", "ecs", "eks"]),
    "GCP": ("engineering", ["gcp", "google cloud", "google cloud platform"]),
    "Azure": ("engineering", ["azure", "microsoft azure"]),
    "Terraform": ("engineering", ["terraform", "iac", "infrastructure as code", "pulumi"]),
    "CI/CD": ("engineering", ["ci/cd", "github actions", "gitlab ci", "jenkins", "circleci"]),
    "Linux": ("engineering", ["linux", "unix", "bash", "shell scripting"]),
    "Observability": ("engineering", ["datadog", "prometheus", "grafana", "opentelemetry", "sentry"]),
    "QA / Automated Testing": ("engineering", ["playwright", "cypress", "selenium", "pytest", "jest", "qa automation", "automated testing", "testes automatizados"]),
    "Cybersecurity": ("engineering", ["cybersecurity", "appsec", "infosec", "owasp", "soc2", "pentesting", "segurança da informação"]),
    # Data & AI
    "Machine Learning": ("data", ["machine learning", "ml", "aprendizado de máquina"]),
    "LLMs & GenAI": ("data", ["llm", "llms", "genai", "generative ai", "rag", "langchain", "openai api", "prompt engineering"]),
    "PyTorch": ("data", ["pytorch"]),
    "TensorFlow": ("data", ["tensorflow", "keras"]),
    "NLP": ("data", ["nlp", "natural language processing", "processamento de linguagem natural"]),
    "Data Engineering": ("data", ["data engineering", "engenharia de dados", "etl", "elt", "data pipelines"]),
    "dbt": ("data", ["dbt"]),
    "Apache Airflow": ("data", ["airflow", "apache airflow"]),
    "Apache Spark": ("data", ["spark", "pyspark", "apache spark", "databricks"]),
    "Snowflake": ("data", ["snowflake"]),
    "BigQuery": ("data", ["bigquery"]),
    "Power BI": ("data", ["power bi", "powerbi"]),
    "Tableau": ("data", ["tableau"]),
    "Looker": ("data", ["looker", "looker studio"]),
    "Pandas": ("data", ["pandas", "numpy", "scikit-learn", "sklearn"]),
    "A/B Testing": ("data", ["a/b testing", "experimentation", "testes a/b"]),
    # Product Management
    "Product Management": ("product", ["product management", "gestão de produtos", "gestao de produtos", "product manager", "pm"]),
    "Product Strategy": ("product", ["product strategy", "estratégia de produto", "product vision"]),
    "Roadmapping": ("product", ["roadmap", "roadmapping", "prioritization"]),
    "Agile / Scrum": ("product", ["agile", "scrum", "kanban", "metodologias ágeis", "sprint"]),
    "Product Discovery": ("product", ["product discovery", "discovery", "prd", "user stories"]),
    "OKRs": ("product", ["okr", "okrs", "kpis"]),
    "Product Analytics": ("product", ["product analytics", "amplitude", "mixpanel", "posthog", "segment"]),
    "Jira / Linear": ("product", ["jira", "linear", "confluence"]),
    # Design & UX
    "Figma": ("design", ["figma", "figjam"]),
    "UX Design": ("design", ["ux", "ux design", "user experience", "experiência do usuário"]),
    "UI Design": ("design", ["ui design", "user interface", "interface design"]),
    "Product Design": ("design", ["product design", "product designer"]),
    "Design Systems": ("design", ["design system", "design systems", "component library"]),
    "User Research": ("design", ["user research", "ux research", "usability testing", "pesquisa com usuários"]),
    "Prototyping": ("design", ["prototyping", "wireframing", "prototipação"]),
    "Accessibility (WCAG)": ("design", ["accessibility", "wcag", "a11y", "acessibilidade"]),
    "Adobe Creative Suite": ("design", ["adobe", "photoshop", "illustrator", "after effects", "indesign"]),
    "Webflow / Framer": ("design", ["webflow", "framer"]),
    # Marketing & Growth
    "Growth Marketing": ("marketing", ["growth marketing", "growth hacking", "acquisition", "retention"]),
    "SEO": ("marketing", ["seo", "search engine optimization", "semrush", "ahrefs"]),
    "Paid Media (Ads)": ("marketing", ["paid media", "google ads", "meta ads", "facebook ads", "linkedin ads", "ppc", "sem", "tráfego pago"]),
    "Content Marketing": ("marketing", ["content marketing", "marketing de conteúdo", "content strategy"]),
    "Copywriting": ("marketing", ["copywriting", "ux writing", "technical writing"]),
    "Email / Lifecycle Marketing": ("marketing", ["email marketing", "lifecycle marketing", "crm marketing", "klaviyo", "braze", "customer.io"]),
    "HubSpot": ("marketing", ["hubspot", "marketo"]),
    "Google Analytics (GA4)": ("marketing", ["google analytics", "ga4", "google tag manager", "gtm"]),
    "Demand Generation": ("marketing", ["demand generation", "demand gen", "lead generation", "abm"]),
    "Social Media": ("marketing", ["social media", "community management", "mídias sociais"]),
    # Sales & Customer Success
    "B2B SaaS Sales": ("sales", ["b2b sales", "saas sales", "enterprise sales", "account executive", "sdr", "bdr", "vendas b2b"]),
    "Customer Success": ("sales", ["customer success", "sucesso do cliente", "onboarding", "account management"]),
    "Salesforce": ("sales", ["salesforce", "sfdc"]),
    "RevOps": ("sales", ["revops", "revenue operations", "sales operations"]),
    "Customer Support": ("sales", ["customer support", "technical support", "zendesk", "intercom", "suporte técnico"]),
    "Solutions Engineering": ("sales", ["solutions engineer", "sales engineer", "pre-sales", "presales"]),
    # Operations, Finance & People
    "Project Management": ("operations", ["project management", "gestão de projetos", "pmp", "program management"]),
    "People Ops / HR": ("operations", ["people ops", "human resources", "recursos humanos", "hris", "people partner"]),
    "Talent Acquisition": ("operations", ["talent acquisition", "recruiting", "tech recruiter", "recrutamento", "sourcing"]),
    "Finance / FP&A": ("operations", ["fp&a", "financial modeling", "accounting", "contabilidade", "financial analysis"]),
    "Excel / Spreadsheets": ("operations", ["excel", "google sheets", "vba", "planilhas"]),
    "Business Operations": ("operations", ["business operations", "bizops", "operations manager", "process improvement", "operações"]),
    "Notion / Automation": ("operations", ["notion", "zapier", "make.com", "airtable", "n8n"]),
    "Legal / Compliance": ("operations", ["gdpr", "lgpd", "compliance", "contract management", "privacy"]),
}

# Precompile regexes for fast, accurate boundary-aware matching
_COMPILED_SKILL_PATTERNS: list[tuple[str, str, list[re.Pattern[str]]]] = []
for _canonical, (_cat, _aliases) in SKILL_TAXONOMY.items():
    patterns = []
    for alias in _aliases:
        escaped = re.escape(alias)
        # Use non-alphanumeric boundaries so C++, C#, .NET, Node.js, CI/CD match reliably
        patterns.append(re.compile(rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])", re.IGNORECASE))
    _COMPILED_SKILL_PATTERNS.append((_canonical, _cat, patterns))

# Alias lookup map (lowercase -> canonical)
ALIAS_TO_CANONICAL: dict[str, str] = {}
for _canonical, (_cat, _aliases) in SKILL_TAXONOMY.items():
    ALIAS_TO_CANONICAL[_canonical.lower()] = _canonical
    for _a in _aliases:
        ALIAS_TO_CANONICAL[_a.lower()] = _canonical

SENIORITY_ORDER: dict[str, int] = {
    "intern": 0,
    "junior": 1,
    "mid": 2,
    "senior": 3,
    "staff": 4,
    "lead": 4,
    "manager": 5,
    "executive": 6,
}

SENIORITY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("executive", re.compile(r"\b(vp|vice president|chief|cto|cpo|cmo|cfo|coo|head of|director|diretor[a]?)\b", re.I)),
    ("manager", re.compile(r"\b(engineering manager|product manager lead|design manager|gerente|manager)\b", re.I)),
    ("staff", re.compile(r"\b(staff|principal|distinguished|architect|especialista)\b", re.I)),
    ("lead", re.compile(r"\b(tech lead|team lead|lead\b|líder técnico|lider tecnico|coordenador[a]?)\b", re.I)),
    ("senior", re.compile(r"\b(senior|sr\.?|sênior|senioridade sênior|iii\b|l5\b)\b", re.I)),
    ("mid", re.compile(r"\b(mid[\s-]?level|pleno|intermediate|ii\b|l4\b)\b", re.I)),
    ("junior", re.compile(r"\b(junior|jr\.?|júnior|entry[\s-]?level|associate|trainee)\b", re.I)),
    ("intern", re.compile(r"\b(intern|internship|estágio|estagiário|estagiaria)\b", re.I)),
]

DOMAIN_TITLE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("engineering", re.compile(r"\b(engineer|developer|software|backend|frontend|full[\s-]?stack|devops|sre|mobile|qa|security|desenvolvedor|engenheiro|programador)\b", re.I)),
    ("data", re.compile(r"\b(data scientist|data engineer|data analyst|analytics|machine learning|ml engineer|ai engineer|bi analyst|cientista de dados|analista de dados)\b", re.I)),
    ("product", re.compile(r"\b(product manager|product owner|product ops|group pm|gerente de produto)\b", re.I)),
    ("design", re.compile(r"\b(designer|ux|ui|brand design|creative director|graphic design|illustrator)\b", re.I)),
    ("marketing", re.compile(r"\b(marketing|growth|seo|content|copywriter|social media|demand gen|brand manager|paid media)\b", re.I)),
    ("sales", re.compile(r"\b(sales|account executive|sdr|bdr|customer success|solutions engineer|revops|support engineer|vendas|sucesso do cliente)\b", re.I)),
    ("operations", re.compile(r"\b(operations|recruiter|talent acquisition|people ops|hr|finance|accountant|legal|project manager|chief of staff|recursos humanos|financeiro)\b", re.I)),
]

LANGUAGE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("English", re.compile(r"\b(english|inglês|ingles|fluent english|c1|c2|b2)\b", re.I)),
    ("Portuguese", re.compile(r"\b(portuguese|português|portugues|pt-br)\b", re.I)),
    ("Spanish", re.compile(r"\b(spanish|espanhol|español)\b", re.I)),
    ("French", re.compile(r"\b(french|francês|frances)\b", re.I)),
    ("German", re.compile(r"\b(german|alemão|alemao)\b", re.I)),
    ("Italian", re.compile(r"\b(italian|italiano)\b", re.I)),
]

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "your", "will", "have", "are", "our",
    "you", "about", "work", "working", "team", "experience", "role", "position", "company",
    "remote", "years", "strong", "skills", "ability", "using", "build", "building", "across",
    "para", "com", "uma", "por", "como", "mais", "sobre", "trabalho", "equipe", "experiência",
    "anos", "conhecimento", "desenvolvimento", "atuacao", "atuação", "empresa", "remoto",
    "including", "looking", "join", "help", "make", "best", "high", "global", "world", "people",
    "new", "time", "based", "full", "part", "level", "must", "preferred", "plus", "required",
    "nice", "bonus", "responsibilities", "requirements", "qualifications", "benefits", "apply",
}

NICE_TO_HAVE_SPLIT_RE = re.compile(
    r"(?:^|\n)\s*(?:nice[\s-]?to[\s-]?have|bonus\s+points?|preferred\s+qualifications?|plus(?:es)?|good\s+to\s+have|diferenciais|desej[áa]vel|ser[áa]\s+um\s+diferencial)\b[:\-\s]*",
    re.I,
)


def normalize_skill_name(skill: str) -> str:
    cleaned = skill.strip()
    if not cleaned:
        return ""
    return ALIAS_TO_CANONICAL.get(cleaned.lower(), cleaned)


@dataclass
class ExtractedSkill:
    name: str
    normalized: str
    category: str


def extract_skills(text: str) -> list[ExtractedSkill]:
    if not text:
        return []
    found: list[ExtractedSkill] = []
    seen: set[str] = set()
    for canonical, category, patterns in _COMPILED_SKILL_PATTERNS:
        if canonical in seen:
            continue
        for pat in patterns:
            if pat.search(text):
                seen.add(canonical)
                found.append(ExtractedSkill(name=canonical, normalized=canonical.lower(), category=category))
                break
    return found


def split_job_skills(text: str) -> tuple[list[str], list[str]]:
    """Separate required vs nice-to-have skills from a job description."""
    if not text:
        return [], []
    match = NICE_TO_HAVE_SPLIT_RE.search(text)
    if not match:
        req = [s.name for s in extract_skills(text)]
        return req, []

    main_part = text[: match.start()]
    bonus_part = text[match.start() :]
    req_skills = [s.name for s in extract_skills(main_part)]
    req_set = set(req_skills)
    nice_skills = [s.name for s in extract_skills(bonus_part) if s.name not in req_set]
    return req_skills, nice_skills


def extract_open_keywords(text: str, limit: int = 25) -> list[str]:
    """Open-vocabulary keyword extractor so niche tools/terms outside the taxonomy still match."""
    if not text:
        return []
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9+#./-]{2,24}", text)
    counts: Counter[str] = Counter()
    for tok in tokens:
        low = tok.lower().strip(".-/")
        if len(low) < 3 or low in STOPWORDS or low.isdigit():
            continue
        if low in ALIAS_TO_CANONICAL:
            continue
        counts[low] += 1
    return [word for word, _ in counts.most_common(limit)]


def detect_seniority(title: str, text: str = "") -> str:
    """Detect seniority primarily from title, falling back to body text."""
    for level, pat in SENIORITY_PATTERNS:
        if title and pat.search(title):
            return level
    snippet = text[:2000] if text else ""
    for level, pat in SENIORITY_PATTERNS:
        if snippet and pat.search(snippet):
            return level
    return "unspecified"


def detect_years_experience(text: str) -> float | None:
    """Extract years of experience from explicit mentions (EN/PT/ES) or resume date ranges."""
    if not text:
        return None
    matches = re.findall(
        r"(\d{1,2})\s*\+?\s*(?:years?|yrs?|anos?|años?)\s*(?:of\s+)?(?:experience|exp\.?|de\s+experi[êe]ncia|de\s+experiencia)?",
        text,
        flags=re.I,
    )
    nums = [int(m) for m in matches if 0 < int(m) <= 30]
    if nums:
        # For job descriptions pick conservative minimum; for resumes this is refined in pdf_parser
        return float(min(nums))
    return None


def detect_domain(title: str, skills: list[ExtractedSkill], text: str = "") -> str:
    for domain, pat in DOMAIN_TITLE_PATTERNS:
        if title and pat.search(title):
            return domain
    if skills:
        cat_counts = Counter(s.category for s in skills)
        top_cat, count = cat_counts.most_common(1)[0]
        if count >= 2:
            return top_cat
    snippet = text[:1500] if text else ""
    for domain, pat in DOMAIN_TITLE_PATTERNS:
        if snippet and pat.search(snippet):
            return domain
    return "general"


def detect_languages(text: str) -> list[str]:
    found = [lang for lang, pat in LANGUAGE_PATTERNS if pat.search(text or "")]
    return found or ["English"]


# Currency conversion approximations to USD annual for fair ranking comparison
FX_TO_USD: dict[str, float] = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "CAD": 0.73,
    "AUD": 0.65,
    "BRL": 0.18,
}


def parse_salary_from_text(text: str) -> tuple[int | None, int | None, str | None, int | None]:
    """Extract salary range and normalized annual USD estimate from job text."""
    if not text:
        return None, None, None, None

    # Matches patterns like "$100,000 - $140,000", "$90k - $120k", "€70k-€90k", "USD 80,000 - 110,000"
    range_re = re.compile(
        r"(?P<curr>\$|€|£|USD|EUR|GBP)\s*(?P<min>\d{2,3}(?:[,\.]\d{3})?|\d{2,3}\s*[kK])\s*(?:-|to|–|—)\s*(?:\$|€|£|USD|EUR|GBP)?\s*(?P<max>\d{2,3}(?:[,\.]\d{3})?|\d{2,3}\s*[kK])(?:\s*/?\s*(?P<period>year|yr|annual|month|mo|hour|hr))?",
        re.I,
    )
    m = range_re.search(text)
    if not m:
        return None, None, None, None

    curr_raw = m.group("curr").upper()
    curr = {"$": "USD", "€": "EUR", "£": "GBP"}.get(curr_raw, curr_raw)

    def _to_int(val: str) -> int:
        v = val.lower().replace(",", "").replace(" ", "")
        if v.endswith("k"):
            return int(float(v[:-1]) * 1000)
        v = v.replace(".", "")
        return int(v)

    s_min = _to_int(m.group("min"))
    s_max = _to_int(m.group("max"))
    period = (m.group("period") or "").lower()

    if period in ("hour", "hr") or (s_max <= 300 and not period):
        # Hourly rate -> annualize (2000h)
        s_min_ann = s_min * 2000
        s_max_ann = s_max * 2000
    elif period in ("month", "mo") or (300 < s_max <= 18000 and not period):
        # Monthly rate -> annualize
        s_min_ann = s_min * 12
        s_max_ann = s_max * 12
    else:
        s_min_ann = s_min
        s_max_ann = s_max

    if s_max_ann < 12000 or s_max_ann > 1_000_000:
        return None, None, None, None

    midpoint = (s_min_ann + s_max_ann) / 2
    annual_usd = int(midpoint * FX_TO_USD.get(curr, 1.0))
    return s_min_ann, s_max_ann, curr, annual_usd
