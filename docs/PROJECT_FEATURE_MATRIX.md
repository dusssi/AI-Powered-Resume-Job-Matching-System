# Project Feature Matrix

| Area | Status | Evidence |
|---|---|---|
| Candidate/recruiter registration and login | VERIFIED WORKING | Backend auth tests |
| JWT validation and role authorization | VERIFIED WORKING | 604-backend-suite auth/role coverage |
| Auth brute-force throttling | VERIFIED WORKING | Login rate-limit test |
| Candidate dashboard | VERIFIED WORKING | Frontend candidate dashboard tests |
| Candidate profile | VERIFIED WORKING | Profile API/component tests |
| PDF/DOCX resume upload and parsing | IMPLEMENTED BUT NOT VERIFIED with live files | Resume API and parser tests |
| Resume privacy/ownership | VERIFIED WORKING | Resume ownership/API tests |
| Sentence-BERT and FAISS matching | IMPLEMENTED BUT NOT VERIFIED | Unit/pipeline tests; live provider unavailable |
| Skill-gap analysis | VERIFIED WORKING | Skill-gap API and frontend tests |
| Learning recommendations/progress | VERIFIED WORKING | Learning API/service/progress tests |
| ATS analysis | VERIFIED WORKING | ATS API tests |
| Resume AI Lab/version/export | VERIFIED WORKING | Resume Lab, PDF/DOCX and version tests |
| Career Copilot | IMPLEMENTED BUT NOT VERIFIED externally | Provider/runtime/API tests; live key absent |
| Job postings and recruiter ownership | VERIFIED WORKING | Recruiter API tests |
| Blind hiring masking | VERIFIED WORKING | Recruiter/bind-hiring tests |
| Applications and lifecycle | VERIFIED WORKING | Application API tests |
| Recruiter application/status review | VERIFIED WORKING | Recruiter application tests |
| PostgreSQL fresh migrations | VERIFIED in isolated tests | PostgreSQL migration tests |
| Live database reconciliation | BLOCKED | Operator approval required |
| Docker Compose configuration | VERIFIED WORKING | `docker compose config` passed |
| CI/CD | PARTIALLY IMPLEMENTED | Workflow exists; live runner result unavailable |
