<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
  <img src="docs/assets/logo.svg" alt="Matron" width="320">
</picture>

**어떤 [Blood](https://github.com/anomalyco/blood) 앱에나 붙이는 관리자 화면. ORM도 웹 프레임워크도 필요 없고, 사용자는 앱의 것을 그대로 씁니다.**

[실행해 보기](#실행해-보기) · [내 앱에서 쓰기](#내-앱에서-쓰기) · [권한 정하기](#권한-정하기) · [데모 상점](examples/README.md) · [아키텍처](docs/architecture.md)

[![CI](https://github.com/devgyurak/matron/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/devgyurak/matron/actions/workflows/ci.yml)
[![Blood 0.0.28](https://img.shields.io/badge/Blood-0.0.28-c52b30)](workspace.blood)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

</div>

<p align="center">
  <a href="README.md">English</a> |
  <a href="README.ko.md">한국어</a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/list-dark.png">
    <img src="docs/assets/list-light.png" alt="검색창, 레코드 표, 등록된 테이블 메뉴가 있는 Matron 목록 화면" width="800">
  </picture>
</p>

> [!WARNING]
> **Matron 0.0.2는 초기 단계의 릴리스이고 API가 바뀝니다.**
> Blood는 초기 프리알파이고, 암호화와 TLS는 보안 감사를 받지 않았습니다. localhost와 내부망에서만 쓰세요.

`@derive(sql.Table)`이 붙은 구조체를 등록하면 목록, 검색, 생성, 수정, 삭제 화면이 생깁니다.
User 테이블은 필요 없습니다. 누가 요청했는지, 무엇을 할 수 있는지는 앱이 정합니다.

- **실수는 빌드에서 멈춥니다.** 컬럼 이름을 잘못 쓰거나 권한 전략을 빠뜨리면 컴파일 오류가 납니다.
- **기본은 차단입니다.** 신원과 권한을 모두 통과하기 전에는 어떤 요청도 테이블에 닿지 않습니다. 어느 한쪽이라도 판단하지 못하면 `503`으로 답합니다.
- **모든 변경이 기록됩니다.** 변경과 기록은 한 트랜잭션이라 한쪽만 남는 일이 없습니다. `Policy.allows_log`가 허용하면 행의 `History`와 전체 `Change log`를 볼 수 있습니다.
- **삭제 전에 영향을 보여 줍니다.** 함께 지워질 행, 바뀔 행, 삭제를 막는 행을 미리 보여 줍니다.
- **SQLite와 PostgreSQL을 지원합니다.** 같은 화면이 양쪽에서 동작합니다.
- **ORM과 웹 프레임워크에 의존하지 않습니다.** 의존성은 Blood 공식 패키지 `sql`, `http`, `html`뿐이라 앱을 다른 무엇에도 묶지 않습니다.
- **JavaScript가 없습니다.** 화면은 서버에서 그리고, 라이트와 다크를 모두 지원합니다.

## 실행해 보기

Git과 [Blood가 지원하는 플랫폼](https://github.com/anomalyco/blood#get-started), 그리고 그 플랫폼의 C 도구가 필요합니다.
설치 스크립트는 그 릴리스에 고정된 버전의 Blood(약 250 MB)를 `~/.blood`에 설치하고 `PATH`는 건드리지 않습니다.

```sh
git clone --branch v0.0.2 https://github.com/devgyurak/matron.git
cd matron
scripts/setup_blood.sh
scripts/blood pkg fetch
scripts/blood build shop.main -o /tmp/matron-shop
```

SQLite 파일로 데모 상점을 띄웁니다.

```sh
MATRON_SQLITE=/tmp/matron-shop.db \
MATRON_CSRF_KEY=0123456789abcdef0123456789abcdef \
MATRON_ADMIN_USER=admin MATRON_ADMIN_PASSWORD=try-matron \
MATRON_COOKIE_SECURE=0 \
/tmp/matron-shop
```

<http://127.0.0.1:8080>을 열고 `admin` / `try-matron`으로 로그인하세요. 이 값들은 로컬에서만 쓰세요.
PostgreSQL, 자기 지점만 보이는 두 번째 계정, 전체 설정은 [예제 문서](examples/README.md)에 있습니다.

## 내 앱에서 쓰기

앱 전체 코드입니다. 테이블 하나와 그 관리자 화면, 로그인 계정이 들어 있습니다. `main.blood`로 저장하세요.

```rust
namespace library

@derive(sql.Table)
@sql.Table(name: "books")
struct Book {
    pub id: i64,
    pub title: str,
    pub author: str,
    pub pages: Option<i64>,
}

layer LibrarySite: matron.Site needs { std.sys.Env } {
    fn models() -> Vec<matron.Model> {
        let b = Book.c()
        [
            matron.model<Book>(.{
                list: [matron.col(b.id), matron.col(b.title), matron.col(b.author)],
                search: [matron.col(b.title), matron.col(b.author)],
                form: [matron.input(b.title), matron.input(b.author), matron.input(b.pages)],
            }),
        ]
    }
    fn theme() -> matron.Theme { matron.Theme { name: "Library" } }
    fn login_url() -> str { matron.LOGIN_PATH }
    fn csrf_key() -> str { std.sys.Env.var("MATRON_CSRF_KEY") ?? "" } // At least 32 bytes.
    fn session_cookie_secure() -> bool { false } // Only for http on 127.0.0.1.
}

pub fn main() fails { std.sys.IoError, http.RouteConflict, sql.Error, matron.AccountError } {
    provide {
        std.sys.Host,
        sql.sqlite.Open("library.db", .{}),
        LibrarySite,
        matron.Identity.Session, // Who is asking: Matron's own accounts.
        matron.Policy.Full,      // What they may do: everything.
        matron.App,
    } {
        let _ = sql.migrate(matron.migrations(1))?
        sql.exec_script("CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL, pages INTEGER)")?
        if sql.scalar<i64>("SELECT COUNT(*) FROM matron_admin_accounts", [])? == 0 {
            matron.create_admin_account("admin", std.sys.Env.var("ADMIN_PASSWORD") ?? "")?
        }
        http.serve(8080)?
    }
}
```

같은 폴더에 `package.blood`로 저장하세요. 새 버전으로 올릴 때는 `tag`를 바꾸고 `blood pkg lock`을 다시 실행하세요.

```rust
Package {
    name: "library"
    entry: "library.main"
    toolchain: "0.0.28"
    caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]
    deps: [
        Dep {
            name: "matron"
            source: .Git { url: "https://github.com/devgyurak/matron.git", tag: "v0.0.2" }
            caps: [.Clock, .Env, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]
        }
        Dep { name: "http", source: .Blood, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }
        Dep { name: "sql", source: .Blood, caps: [.Clock] }
        Dep { name: "sql.sqlite", source: .Blood, caps: [.Clock, .Fs, .Random, .Stdio] }
    ]
    grants: [
        Grant { source: .Blood, via: ["http", "schedule"], caps: [.Clock] }
        Grant { source: .Blood, via: ["http", "tls"], caps: [.Fs] }
        Grant { source: .Blood, via: ["http", "tls.io"], caps: [.Fs, .Net] }
        Grant { source: .Blood, via: ["sql.sqlite", "bsqlite"], caps: [.Clock, .Fs, .Random, .Stdio] }
    ]
}
```

`blood` 명령이 `PATH`에 있어야 합니다. 없으면 [Blood를 설치](https://github.com/anomalyco/blood#get-started)하세요. 고정된 0.0.28는 Blood가 알아서 내려받습니다.

실행한 뒤 <http://127.0.0.1:8080>에서 `admin` / `try-matron`으로 로그인하세요. 첫 실행은 전체를 컴파일하느라 1분쯤 걸릴 수 있습니다.

```sh
blood pkg lock
MATRON_CSRF_KEY=0123456789abcdef0123456789abcdef ADMIN_PASSWORD=try-matron blood run
```

### 컴파일러가 잡아 주는 것

`b.autor`라고 쓰면 `blood check`가 이렇게 답합니다.

```text
unknown_field: no `autor` field on library.Book.Cols: did you mean `author`?
```

`matron.Policy.Full`을 빼면 앱이 아예 만들어지지 않습니다.

```text
missing_provider: layer `matron.AppLayer` needs `matron.Policy`, which nothing provides here
```

## 권한 정하기

테이블, 페이지, 액션에 대한 모든 요청은 두 서비스가 판단합니다. 각각 레이어를 고르거나 직접 작성합니다.

| 서비스 | 레이어 | 용도 |
|---|---|---|
| `Identity` | `matron.Identity.Session` | Matron 자체 계정과 로그인 화면 |
| | `matron.Identity.ProxyHeader` | 회사 SSO 프록시가 서명한 토큰 |
| | 직접 작성 | 앱에 이미 있는 사용자 |
| `Policy` | `matron.Policy.ReadOnly` | 보기만 허용 |
| | `matron.Policy.Full` | 로그인한 모두에게 전부 허용 |
| | `matron.Policy.ByRole` | 역할별로 테이블, 액션, 행 단위까지 |
| | 직접 작성 | 그 밖의 규칙. 단독으로 쓰거나 위 레이어를 감싸서 |

허용 범위 밖의 행은 목록, 검색, 상세, 선택지, 삭제 미리보기 어디에도 나오지 않고 바꿀 수도 없습니다.

변경 기록 화면은 별도의 테이블 권한 `Policy.allows_log`를 쓰며 기본값은 거부입니다. `Policy.Full`은 이것을 허용하므로, `Policy.Full`을 감싸는 정책에서 기록을 닫아 두려면 `allows_log`를 직접 재정의해야 합니다. `..`로 위임하면 이 허용이 그대로 이어집니다.

## 입맛에 맞게 바꾸기

| 바꿀 것 | 방법 |
|---|---|
| 이름, 로고, 강조색, 추가 CSS | `matron.Theme` |
| 컬럼 이름, 정렬, 셀 모양 | `matron.col`, `matron.cell` |
| 목록 정렬, 기본 정렬 순서, 정렬 가능한 셀 | `matron.col(...).sortable(...)`, `matron.asc`, `matron.desc`, `matron.model`의 `order` |
| 입력 필드 | `matron.input`, `matron.widget`, `matron.choices`, `matron.foreign_key` |
| 외래 키 라벨과 링크 | `matron.foreign_key`, `matron.optional_foreign_key`, `matron.model`의 `relations` |
| 화면 주변의 추가 영역 | `matron.Views` |
| 행에 대해 내 코드를 실행하는 버튼 | `matron.action`, `matron.Actions` |
| 직접 만든 페이지 | `matron.page`, `matron.Pages` |

화면을 그리는 함수는 `html.Html`을 반환하므로 값이 이스케이프됩니다. 자세한 내용은 [공개 API](docs/architecture.md#public-app-surface)에 있고, [데모 상점](examples/shop/src/shop.blood)이 대부분을 사용합니다.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/delete-dark.png">
    <img src="docs/assets/delete-light.png" alt="함께 지워질 행, 바뀔 행, 삭제를 막는 행을 보여 주는 삭제 미리보기" width="800">
  </picture>
</p>

## 앞으로의 방향

- **ORM:** Blood에서 자리 잡는 ORM이 한두 개 나오면 1급으로 지원합니다. ORM 없이도 계속 쓸 수 있습니다.
- **실서비스:** Blood의 암호화와 TLS가 보안 감사를 마치면, 공개망에서 실제 사용자가 쓰는 관리자로 쓸 수 있게 합니다.

목표와 현재 범위는 [기획서](docs/spec.md#goals-and-non-goals)에 있습니다.

## 개발에 참여하기

```sh
scripts/blood test                   # 테스트
python3 scripts/agentic/checks.py    # 전체 검사
```

PR은 `develop`으로 보내 주세요. 사람과 코딩 에이전트가 따를 규칙은 [`AGENTS.md`](AGENTS.md), 코드 설명은 [아키텍처](docs/architecture.md), 그렇게 만든 이유는 [결정 기록](docs/decisions.md)에 있습니다. 링크된 문서는 영어입니다.

## 라이선스

[Apache-2.0](LICENSE)
