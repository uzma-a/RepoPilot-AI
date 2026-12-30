# Gold answers to verify

Open each link, check that the lines answer the question and that nothing is missing, then set `verified` to `true` in `template_dev.json`.

- **q01** How is the current user authenticated from the token?
  - [backend/app/api/deps.py 30-46](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/api/deps.py#L30-L46)
- **q02** Where are access tokens created and signed?
  - [backend/app/core/security.py 22-26](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/core/security.py#L22-L26)
- **q03** What happens when a user logs in with email and password?
  - [backend/app/api/routes/login.py 23-42](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/api/routes/login.py#L23-L42)
  - [backend/app/crud.py 45-60](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/crud.py#L45-L60)
- **q04** How are passwords hashed?
  - [backend/app/core/security.py 11-16](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/core/security.py#L11-L16)
  - [backend/app/core/security.py 35-36](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/core/security.py#L35-L36)
- **q05** Are old password hashes upgraded when a user signs in?
  - [backend/app/crud.py 45-60](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/crud.py#L45-L60)
  - [backend/app/core/security.py 29-32](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/core/security.py#L29-L32)
- **q06** Which check restricts endpoints to superusers?
  - [backend/app/api/deps.py 52-57](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/api/deps.py#L52-L57)
- **q07** Where is user registration handled?
  - [backend/app/api/routes/users.py 146-159](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/api/routes/users.py#L146-L159)
- **q08** How is the first superuser created?
  - [backend/app/core/db.py 15-33](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/core/db.py#L15-L33)
- **q09** Why does password recovery give the same response for unknown emails?
  - [backend/app/api/routes/login.py 53-74](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/api/routes/login.py#L53-L74)
- **q10** A user gets 'Inactive user' when calling a protected endpoint. Where does that come from?
  - [backend/app/api/deps.py 30-46](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/api/deps.py#L30-L46)
- **q11** Users are sent back to the login page unexpectedly. What in the frontend does that?
  - [frontend/src/main.tsx 22-38](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/frontend/src/main.tsx#L22-L38)
- **q12** How does the frontend attach the token to API requests?
  - [frontend/src/main.tsx 17-20](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/frontend/src/main.tsx#L17-L20)
- **q13** Where does the frontend store the token after login?
  - [frontend/src/hooks/useAuth.ts 41-46](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/frontend/src/hooks/useAuth.ts#L41-L46)
- **q14** Which parts of a password reset depend on update_user?
  - [backend/app/api/routes/login.py 77-97](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/api/routes/login.py#L77-L97)
  - [backend/app/crud.py 20-31](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/crud.py#L20-L31)
- **q15** How is refresh token rotation implemented?
  - No answer should exist. Search the repository to confirm.
