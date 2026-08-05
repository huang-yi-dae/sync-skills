[Docs.rs](/)

* env\_proxy-0.4.1

  + env\_proxy 0.4.1
  + [Permalink](/env_proxy/0.4.1/env_proxy/ "Get a link to this specific version")
  + [Docs.rs crate page](/crate/env_proxy/latest "See env_proxy in docs.rs")
  + [MIT](https://spdx.org/licenses/MIT) OR [Apache-2.0](https://spdx.org/licenses/Apache-2.0)
  + 28 June 2026

  + Links
  + [Homepage](https://github.com/inejge/env_proxy)
  + [Documentation](https://inejge.github.io/env_proxy "Canonical documentation")
  + [Repository](https://github.com/inejge/env_proxy)
  + [crates.io](https://crates.io/crates/env_proxy "See env_proxy in crates.io")
  + [Source](/crate/env_proxy/latest/source/ "Browse source of env_proxy-0.4.1")

  + Owners
  + [inejge](https://crates.io/users/inejge)

  + Dependencies
  + - [log ^0.4
      *normal*](/log/%5E0.4/)
    - [url ^2
      *normal*](/url/%5E2/)
    - [lazy\_static ^1
      *dev*](/lazy_static/%5E1/)

  + Versions

  + [**100%**
    of the crate is documented](/crate/env_proxy/latest)
* Platform
  + [x86\_64-unknown-linux-gnu](/crate/env_proxy/latest/target-redirect/env_proxy/)
* [Feature flags](/crate/env_proxy/latest/features "Browse available feature flags of env_proxy-0.4.1")

* docs.rs
  + [About docs.rs](/about)
  + [Badges](/about/badges)
  + [Builds](/about/builds)
  + [Metadata](/about/metadata)
  + [Shorthand URLs](/about/redirections)
  + [Download](/about/download)
  + [Rustdoc JSON](/about/rustdoc-json)
  + [Build queue](/releases/queue)
  + [Privacy policy](https://foundation.rust-lang.org/policies/privacy-policy/#docs.rs)

* Rust
  + [Rust website](https://www.rust-lang.org/)
  + [The Book](https://doc.rust-lang.org/book/)
  + [Standard Library API Reference](https://doc.rust-lang.org/std/)
  + [Rust by Example](https://doc.rust-lang.org/rust-by-example/)
  + [The Cargo Guide](https://doc.rust-lang.org/cargo/guide/)
  + [Clippy Documentation](https://doc.rust-lang.org/nightly/clippy)

[Skip to main content](#main-content)

## Crate env\_proxy

## [env\_proxy](../env_proxy/index.html)0.4.1

* [All Items](all.html)

### Sections

* [Getting Started](#getting-started "Getting Started")
* [Examples](#examples "Examples")

### [Crate Items](#structs)

* [Structs](#structs "Structs")
* [Functions](#functions "Functions")

# Crate env\_proxy Copy item path

[Source](../src/env_proxy/lib.rs.html#1-544)

Expand description

Determine proxy parameters for a URL from the environment.

Environment variables are one way to request the use of an HTTP proxy server for
outgoing connections in many command-line applications. *Which* environment variable
will be used depends on the target URL and the convention used by the application
(or, customarily, the connection library that it uses.)

This crate aims to replicate the convention of the **curl** library and offer it
behind a simple API: in most cases, a single function, `for_url()`, which accepts
a target URL and returns the proxy parameters, if applicable. The method for determining
the parameters is described in detail in that function’s documentation.

## [§](#getting-started)Getting Started

Add the following to the `[dependencies]` section of your `Cargo.toml`:

```
env_proxy = "0.3"
```

If you’re using the 2015 edition of Rust, import the crate to your crate root:

```
extern crate env_proxy;
```

## [§](#examples)Examples

To determine proxy parameters for `http://www.example.org`:

```
use env_proxy;
use url::Url;

let url = Url::parse("http://www.example.org").unwrap();
if let Some(proxy) = env_proxy::for_url(&url).host_port() {
    println!("Proxy host: {}", proxy.0);
    println!("Proxy port: {}", proxy.1);
}
```

## Structs[§](#structs)

[ProxyUrl](struct.ProxyUrl.html "struct env_proxy::ProxyUrl")
:   A wrapper for the proxy URL retrieved from the environment.

## Functions[§](#functions)

[for\_url](fn.for_url.html "fn env_proxy::for_url")
:   Determine proxy parameters for a URL by examining the environment variables.

[for\_url\_str](fn.for_url_str.html "fn env_proxy::for_url_str")
:   Determine proxy parameters for a URL given as a string.