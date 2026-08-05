[Docs.rs](/)

* rustls-native-certs-0.8.4

  + rustls-native-certs 0.8.4
  + [Permalink](/rustls-native-certs/0.8.4/rustls_native_certs/ "Get a link to this specific version")
  + [Docs.rs crate page](/crate/rustls-native-certs/latest "See rustls-native-certs in docs.rs")
  + [Apache-2.0](https://spdx.org/licenses/Apache-2.0) OR [ISC](https://spdx.org/licenses/ISC) OR [MIT](https://spdx.org/licenses/MIT)
  + 01 June 2026

  + Links
  + [Homepage](https://github.com/rustls/rustls-native-certs)
  + [Repository](https://github.com/rustls/rustls-native-certs)
  + [crates.io](https://crates.io/crates/rustls-native-certs "See rustls-native-certs in crates.io")
  + [Source](/crate/rustls-native-certs/latest/source/ "Browse source of rustls-native-certs-0.8.4")

  + Owners
  + [ctz](https://crates.io/users/ctz)
  + [djc](https://crates.io/users/djc)
  + [github:rustls:publishers](https://crates.io/teams/github%3Arustls%3Apublishers)

  + Dependencies
  + - [rustls-pki-types ^1.10
      *normal*](/rustls-pki-types/%5E1.10/)
    - [ring ^0.17
      *dev*](/ring/%5E0.17/)
    - [rustls ^0.23
      *dev*](/rustls/%5E0.23/)
    - [rustls-webpki ^0.103
      *dev*](/rustls-webpki/%5E0.103/)
    - [serial\_test ^3
      *dev*](/serial_test/%5E3/)
    - [tempfile ^3.5
      *dev*](/tempfile/%5E3.5/)
    - [untrusted ^0.9
      *dev*](/untrusted/%5E0.9/)
    - [webpki-roots ^1
      *dev*](/webpki-roots/%5E1/)
    - [x509-parser ^0.18
      *dev*](/x509-parser/%5E0.18/)
    - [openssl-probe ^0.2
      *normal*](/openssl-probe/%5E0.2/)
    - [security-framework ^3
      *normal*](/security-framework/%5E3/)
    - [schannel ^0.1
      *normal*](/schannel/%5E0.1/)

  + Versions

  + [**47.06%**
    of the crate is documented](/crate/rustls-native-certs/latest)
* Platform
  + [x86\_64-unknown-linux-gnu](/crate/rustls-native-certs/latest/target-redirect/rustls_native_certs/)
* [Feature flags](/crate/rustls-native-certs/latest/features "Browse available feature flags of rustls-native-certs-0.8.4")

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

## Crate rustls\_native\_certs

## [rustls\_native\_certs](../rustls_native_certs/index.html)0.8.4

* [All Items](all.html)

### [Crate Items](#structs)

* [Structs](#structs "Structs")
* [Enums](#enums "Enums")
* [Functions](#functions "Functions")

# Crate rustls\_native\_certs Copy item path

[Source](../src/rustls_native_certs/lib.rs.html#1-517)

Expand description

rustls-native-certs allows rustls to use the platform’s native certificate
store when operating as a TLS client.

It provides a single function [`load_native_certs()`](fn.load_native_certs.html "fn rustls_native_certs::load_native_certs"), which returns a
collection of certificates found by reading the platform-native
certificate store.

If the SSL\_CERT\_FILE environment variable is set, certificates (in PEM
format) are read from that file instead.

If you want to load these certificates into a `rustls::RootCertStore`,
you’ll likely want to do something like this:

```
let mut roots = rustls::RootCertStore::empty();
for cert in rustls_native_certs::load_native_certs().expect("could not load platform certs") {
    roots.add(cert).unwrap();
}
```

## Structs[§](#structs)

[CertificateResult](struct.CertificateResult.html "struct rustls_native_certs::CertificateResult")
:   Results from trying to load certificates from the platform’s native store.

[Error](struct.Error.html "struct rustls_native_certs::Error")

## Enums[§](#enums)

[ErrorKind](enum.ErrorKind.html "enum rustls_native_certs::ErrorKind")

## Functions[§](#functions)

[load\_certs\_from\_paths](fn.load_certs_from_paths.html "fn rustls_native_certs::load_certs_from_paths")
:   Load certificates from the given paths.

[load\_native\_certs](fn.load_native_certs.html "fn rustls_native_certs::load_native_certs")
:   Load root certificates found in the platform’s native certificate store.