/**
 * URETILMIS DOSYA — ELLE DUZENLEME (elle yapilan degisiklik ilk uretimde KAYBOLUR).
 *
 * KAYNAK: urunler.json — "konfigur" alani tasiyan urunler (TEK KAYNAK).
 * URET  : python3 tools/konfigur-bundle-kapisi.py --yaz
 * KAPI  : python3 tools/konfigur-bundle-kapisi.py   (deploy.yml'de BLOKLAYICI; artefakt
 *         bayatsa CI KIRMIZI yanar -> "urun eklendi, ayna guncellenmedi" penceresi kapali)
 *
 * NEDEN AYRI ARTEFAKT: tum urunler.json (13k+ urun) Worker bundle'ina katilamaz (script
 * boyutu). Yalniz konfigur objeleri turetilir. Anahtar = urunler.json'daki kebab-id;
 * eslesmezse index.js konfigur kolu urunu GORMEZ -> konfigur-beklenen.js fail-closed kapisi
 * kalemi 400'e dusurur (sessizce sabit fiyata DUSMEZ).
 *
 * Konfigur verisi public (matematik + aralik + renk/malzeme); sir icermez.
 */


/** id -> konfigur objesi (urunler.json'dan TURETILMIS; id'ye gore sirali). */
const VERI = {
  "agac-kabuklu-orman-ruhu-kafatasi-maskesi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 241,
      "min": 241,
      "varsayilan": 241
    },
    "fiyatCapalari": [
      [
        241,
        2410
      ],
      [
        241,
        2410
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "ahsap-tabut-duvar-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "alev-hukumdari-fantastik-ates-tac": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 224,
      "min": 224,
      "varsayilan": 224
    },
    "fiyatCapalari": [
      [
        224,
        2240
      ],
      [
        224,
        2240
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "anka-kusu-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 669.09,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "at-bustu-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 267.47,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "at-figuru-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 269.34,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "ates-ejderhasi-duvar-basi-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "ay-yiyen-asimetrik-korku-maskesi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 246,
      "min": 246,
      "varsayilan": 246
    },
    "fiyatCapalari": [
      [
        246,
        2460
      ],
      [
        246,
        2460
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "aya-park-etmis-ufo-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "balina-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 213.12,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "beyinli-kafatasi-bust-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "biyolojik-tehlike-kapi-tabelasi-uyari-plakasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "biyomekanik-korku-duvar-rafi-sergi-askisi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Genişlik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "boga-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 77.27,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "boynuzlu-kafatasi-masa-ustu-duzenleyici-kase": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "buruk-govdeli-fantastik-bonsai-agaci": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "buyulu-mana-iksiri-sisesi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "capa-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 319.18,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "cizgi-film-tarzi-tahta-kilic-propu": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Uzunluk",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "cthulhu-idolu-antik-kalinti-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "damlayan-birikinti-raf-aksesuari": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Genişlik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "dikenli-kabuklu-kaplumbaga-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "dikenli-kalp-gul-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "dort-yaprakli-yonca-anahtarlik": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "dusuk-poligon-topuz-anahtarligi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "ejderha-kafatasi-masa-ustu-kase": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-alman-coban-kopegi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-balina-kopekbaligi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-balkabagi-kedisi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-capa-baslikli-su-ejderhasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-cekic-kopekbaligi-klasik": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-cekic-kopekbaligi-yeni-tip": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-deniz-yildizi-stres-oyuncagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-gecko-kertenkele-stres-oyuncagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-japon-ejderhasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-kadim-ejderha-yumurtasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-kambur-balina": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-kaplan-kopekbaligi-seti": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-kucak-kedisi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-kucak-kedisi-seti": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-leopar-gekosu": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-liopleurodon": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-liopleurodon-seti": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-mavi-cin-ejderhasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-mosasaurus": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-mosasaurus-kombo-seti": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-palyaco-baligi-stres-oyuncagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-plesiosaurus-nessie": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-shiba-inu-kopegi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-tanuki-rakun-kopegi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-tekir-kedi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-tilki-masa-oyuncagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-timsah-stres-oyuncagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-tombul-kedi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-uc-renkli-kedi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-uzun-govdeli-kadim-kedi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-uzun-tuylu-kedi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-vatoz-stres-oyuncagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eklemli-yaprak-ejderhasi-seti": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eriyen-buzlu-cubuk-dondurma-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "eriyen-lolipop-masa-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "etcil-bitki-fantastik-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "fener-baligi-iskeleti-duvar-trofesi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "futuristik-akilli-saat-standi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 104,
      "min": 104,
      "varsayilan": 104
    },
    "fiyatCapalari": [
      [
        104,
        1248
      ],
      [
        104,
        1248
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "gelecekci-ankh-duvar-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "geometrik-gergedan-heykeli-modern-hayvan-dekoru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 192,
      "min": 192,
      "varsayilan": 192
    },
    "fiyatCapalari": [
      [
        192,
        2304
      ],
      [
        192,
        2304
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "geyik-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 55.68,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "gizemli-alev-lambasi-fantastik-led-isik": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "gotik-kafatasi-iskelet-anahtar-duvar-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "gotik-kafatasi-kitap-arasi-dekoru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 120,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        120,
        1440
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "gozsuz-ogre-fantastik-canavar-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "gozu-bagli-baykus-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 346.49,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "grafiti-adam-sprey-kutusu-karakter-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "halka-frizbi-ucan-halka-disk": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Çap",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "hayalet-govdeli-kutuk-saksi-ve-kalemlik": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "helezon-kalemlik-saklama-bardagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "ihtilaf-elmasi-kaideli-heykel": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "isirilmis-elma-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "iskelet-ejderha-masa-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "iskelet-kedi-karikatur-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kafatasi-patlamasi-kemik-yildiz-duvar-dekoru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Çap",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kafatasi-vazo-genis-agizli-heykelsi-vazo": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kafatasli-bomba-karanlik-raf-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kaktus-masa-figuru-saksili-karakter": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kalp-seklinde-led-mumluk": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 113,
      "min": 113,
      "varsayilan": 113
    },
    "fiyatCapalari": [
      [
        113,
        1356
      ],
      [
        113,
        1356
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kan-portali-duvar-mumlugu-ve-askisi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 243,
      "min": 243,
      "varsayilan": 243
    },
    "fiyatCapalari": [
      [
        243,
        2430
      ],
      [
        243,
        2430
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kapi-ustu-uyari-tabelasi-kapi-gecme-yasak-bolge": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kar-tanesi-duvar-dekoru-ve-susu-seti": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Çap",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kara-dikenli-canavar-kurt-duvar-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kase-kafali-figur-saklama-kabi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kaya-bardak-altligi-fantastik-tas-altlik": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Çap",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kemik-ejderha-ouroboros-duvar-dekoru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Çap",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kizgin-yuzlu-buyucu-sapkasi-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kizgin-yuzlu-cizgi-karakter-cosplay-maskesi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 229,
      "min": 229,
      "varsayilan": 229
    },
    "fiyatCapalari": [
      [
        229,
        2290
      ],
      [
        229,
        2290
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kral-kobra-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kudurmus-kedi-modul-tasarim-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kurt-heykeli-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 239222.8,
      "refYukseklikMm": 1899.739
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kurt-maskesi-acili-yirtici-cosplay-maskesi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "kurutulmus-kafa-anahtarligi-dikisli-gozler": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "magara-adami-krag-karakter-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "mantar-duvar-rafi-organik-islevsel-sanat": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Genişlik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "mini-eklemli-balina-kopekbaligi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "mini-eklemli-japon-ejderhasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "mini-eklemli-kaplan-kopekbaligi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "mini-eklemli-yaprak-ejderhasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "minimal-dis-fircasi-ve-macun-standi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 76,
      "min": 76,
      "varsayilan": 76
    },
    "fiyatCapalari": [
      [
        76,
        988
      ],
      [
        76,
        988
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "mr-bones-iskelet-kase-tutucu": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "olu-kafali-guve-duvar-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "omurga-hilal-duvar-dekoru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Çap",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "orta-boy-eklemli-cin-ejderhasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "orta-boy-eklemli-japon-ejderhasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "orta-boy-eklemli-yaprak-ejderhasi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "retro-hayalet-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "sarmal-yumurta-lambasi-led-mum-icin": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 89,
      "min": 89,
      "varsayilan": 89
    },
    "fiyatCapalari": [
      [
        89,
        1157
      ],
      [
        89,
        1157
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "sarmasik-yapraklari-kablo-susu": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "savas-yarali-kafatasi-karanlik-dekor-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "seytan-gargoyle-kapi-tokmagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 220,
      "min": 220,
      "varsayilan": 220
    },
    "fiyatCapalari": [
      [
        220,
        2200
      ],
      [
        220,
        2200
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "seytani-cin-masa-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "sicrayan-buyuk-beyaz-kopekbaligi-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "sifa-iksiri-sisesi-fantastik-mini-vazo": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "sinsi-siyam-kedisi-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "sonsuzluk-dugumu-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 133.94,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "sonsuzluk-halkasi-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 221.9,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "soyut-boga-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 247.33,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "surukleme-ahsap-gemi-dumeni-duvar-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Çap",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "tas-cerceveli-prizma-minyatur-sergi-standi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "tedirgin-kara-kedi-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "tiki-kafatasi-led-mumluk": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 68,
      "min": 68,
      "varsayilan": 68
    },
    "fiyatCapalari": [
      [
        68,
        1020
      ],
      [
        68,
        1020
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "uc-bilge-iskelet-figur-seti": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "uc-bilge-uzayli-figur-seti": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "uc-bilge-yaratik-figur-seti": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "uykulu-eklemli-ahtapot-stres-oyuncagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "vampir-kafatasi-kitap-arasi-dekoru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 120,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        120,
        1440
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "voronoi-desenli-organik-delikli-maske": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 233,
      "min": 233,
      "varsayilan": 233
    },
    "fiyatCapalari": [
      [
        233,
        2330
      ],
      [
        233,
        2330
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "yakut-tilsim-anahtarligi-ve-kolye-ucu": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "yaprak-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 33.57,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "yarasa-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 171.99,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "yari-insan-yari-canavar-donusum-figuru": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "yarim-yuz-kafatasi-maskesi-sessizlikte-dovulmus": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "yazici-qr-kod-gizleme-kapagi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boy",
      "max": 46,
      "min": 46,
      "varsayilan": 46
    },
    "fiyatCapalari": [
      [
        46,
        900
      ],
      [
        46,
        900
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "yeleli-at-bustu-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 152.83,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "yelkenli-serit-dekoratif-figur": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "hacim": {
      "refHacimCm3": 51.58,
      "refYukseklikMm": 150
    },
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 2,
      "Diğer": 1,
      "Gri": 1,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "zehirli-elma-kafatasi-anahtarligi": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Boyut",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri"
    ],
    "varsayilanMalzeme": "PLA"
  },
  "zombi-t-rex-heykeli": {
    "boyutMm": {
      "adim": 10,
      "etiket": "Yükseklik",
      "max": 250,
      "min": 60,
      "varsayilan": 150
    },
    "fiyatCapalari": [
      [
        60,
        900
      ],
      [
        250,
        2500
      ]
    ],
    "fiyatModu": "dogrusal",
    "gorselOrnek": true,
    "malzemeler": [
      {
        "ad": "PLA",
        "katsayi": 1
      },
      {
        "ad": "PETG",
        "katsayi": 1.3
      },
      {
        "ad": "ASA",
        "katsayi": 1.6
      }
    ],
    "renkGorselIndeks": {
      "Beyaz": 0,
      "Diğer": 0,
      "Gri": 0,
      "Siyah": 0
    },
    "renkler": [
      "Siyah",
      "Beyaz",
      "Gri",
      "Diğer"
    ],
    "varsayilanMalzeme": "PLA"
  }
};

export const KONFIGURLAR = new Map(Object.entries(VERI));

export default KONFIGURLAR;
