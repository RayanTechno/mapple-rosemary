# Reference repositories

Gathered 2026-12-11 in `../REFS/<owner>-<repo>/` (outside this repository, next to it).
Each one is a tarball of the branch at the commit below (branch head when it was
downloaded), not a git clone: re-clone it as a git repository when its history is
needed. This port itself starts from `KittenPro/mapple-rosemary` at the first row.

| Repository | Branch | Commit | Why it is here |
| --- | --- | --- | --- |
| KittenPro/mapple-rosemary | main | 2e1f2b54afb9a1f88c4e40198cb91a8e84bdeb5f | Open Mapple for this phone: the base of this port |
| open-mapple/manifest | main | 52602bca8c75bb569e113e365240a60fa6f589e2 | upstream Open Mapple manifest |
| open-mapple/mapple_gpu_mali | main | f893fed9bd8ff26daf1a3303e42b96ac29335b8b | Metal front end on Mesa Panfrost for Mali |
| tuxymuxy/ios-begonia | main | b0d8b78d5053322fd8a3328fa97dcab0ebcef429 | closest MT6785 port (same SoC and Mali-G76 MC4) |
| kKekerem/begonia-ios | main | 527052563dddf3e8d539c3010a4d53541bfebe7b | iOS 18 (xnu-11215 + Renegade) on MT6785 |
| criollojoel10/hakios-begonia | main | 913b2aac5abfeff216798431c3462105a889268d | MTK chainloader, dual boot, ramoops/microSD logs |
| kalpakprod/mt6785-linux | main | c9106500a001521ef11f17a90d5faebbfca63d21 | mainline Linux for rosemary: verified hardware map |
| KiryxaMeow/begonia-UEFI | main | 56c27c3673ae5ba532446240ffe64a603cf1d200 | Mu-Silicium UEFI port on MT6785 |
| malthiscode/ios-b1lte | main | 0dfd34067aad8424d2726660a0cfc146d3a8b4ee | iOS 26 on Galaxy S10: Metal on Mali-G76 |
| akshaynexus/iOSPlus10 | main | 146e889430bab755329dde7104cc0fa002f44bfb | boot log/panic/USB debug patches, `op10tool` |
| akshaynexus/OneiOS | main | 262db8bd07c38356b84aeca6da9938e1c4da0d2d | `oneios-tool`, hosted-boot debug path |
| Dracen-W/UniXNU-merlinx | iOS | 457c07973bd62a2701df212461d61aec476102ff | MT6768 UniXNU porting record |
| LineageOS/android_device_xiaomi_rosemary | lineage-24.0 | 5f6de9f809b13816687e946b0ff67b236ba3b5a3 | the phone's Android device configuration |
