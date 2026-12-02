# Dal envanteri — 2 Aralık 2026

Bu liste dokümantasyon düzenlemesinden önceki 14 dalı gösterir. Bir dalın eski veya aynı commit üzerinde olması tek başına silme gerekçesi değildir.

| Dal | Commit | Rol |
|---|---|---|
| `ana` | [`eca534c7`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/eca534c70e9998cb696571ae5510b1766c082d3c) | Depo rehberi |
| `arsiv/tum-dallar-20261130` | [`43e1108e`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/43e1108e3f254f858832123e94b982980c2560e6) | Tarihsel arşiv |
| `claude/1.1.6-a4-dogrulama` | [`401258c2`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/401258c262274875673f86e016c39757b64eed04) | 1.1.6 ile aynı commit; silmeden önce bağımlılık kontrolü |
| `kaynak/1.1.3` | [`89d2bd93`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/89d2bd934c325ad486161dc25aedabfd2e3c32d0) | Sabit sürüm kaynağı |
| `kaynak/1.1.4` | [`e5013a88`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/e5013a88ee12281b31d363ab5cf0125ae170d9ec) | Sabit sürüm kaynağı |
| `kaynak/1.1.5` | [`b885f390`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b885f390ef6a8266ad364555c2e809855eb46ef7) | Sabit sürüm kaynağı |
| `kaynak/1.1.6` | [`401258c2`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/401258c262274875673f86e016c39757b64eed04) | Sabit sürüm kaynağı |
| `paket-test-data` | [`678cdf17`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/678cdf17b167b930d2322065c3b174487bfff082) | Paket test girdileri |
| `work/lemmylevni-1.1.3-yamalar` | [`6ed5ff95`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/6ed5ff95478a367e69be516ea1748fe243b4fd61) | Yama geçmişi; koru |
| `work/lemmylevni-1.1.4-yamalar` | [`51b85523`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/51b855233aa61b843d45a6ad842b3978b0400eb1) | Yama geçmişi; koru |
| `work/lemmylevni-1.1.5-yamalar` | [`261dad23`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/261dad230ec731056e8f5a298893d66cc295bd68) | Yama geçmişi; koru |
| `work/lemmylevni-1.1.5` | [`b885f390`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/b885f390ef6a8266ad364555c2e809855eb46ef7) | 1.1.5 ile aynı commit; silmeden önce bağımlılık kontrolü |
| `work/lemmylevni-1.1.6-yamalar` | [`190f555a`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/190f555a873d9a27927d431b89dc91dcde823f01) | Yama geçmişi; koru |
| `work/lemmylevni-1.1.6` | [`8d38652b`](https://github.com/temelturhandestanoglu-beep/lemm-v1-/commit/8d38652b92adefd81e071dd0ccfa5e1cf4afb9db) | 1.1.6 kaynağının 28 commit gerisinde; yerel doğrulama dalıyla karıştırma |

## Karşılaştırma bulguları

- `work/lemmylevni-1.1.6`: `kaynak/1.1.6` ile karşılaştırmada 0 ileride, 28 geride.
- `work/lemmylevni-1.1.4-yamalar`: kendi sürüm kaynağına göre 13 ileride, 13 geride.
- `work/lemmylevni-1.1.6-yamalar`: kendi sürüm kaynağına göre 22 ileride, 51 geride.
- 1.1.3 ve 1.1.5 yama dalları için GitHub compare ortak ata bulamadı (404). Bu dalları silme; yama geçmişi ayrıca korunmalıdır.
- Denetim başında açık PR ve issue bulunmadı. Bu çalışma için yalnız `work/depo-duzeni-ajan-rehberi` oluşturuldu.

## Gelecekteki temizlik kuralı

Silme öncesinde açık PR, CI referansı, yerel çalışan ajan ve release/tag bağımlılıkları kontrol edilir. Dal ucu SHA'sı arşivlenir ve arşivde erişilebilirliği doğrulanır. Ayrışan geçmişler birleştirilmez veya zorla taşınmaz. Depo sahibinin açık silme yetkisi olmadan işlem yapılmaz.
