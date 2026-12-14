<?php
declare(strict_types=1);

/**
 * Covertype model in pure PHP: validation, preprocessing (recovered scaler,
 * engineered features, one-hot) and Random Forest inference from JSON exported
 * by backend/export_model_json.py.
 */
final class CovertypeModel
{
    /** @var array<string,mixed> */
    private array $meta;
    /** @var array<int,array<string,mixed>>|null */
    private ?array $forest = null;
    private string $dir;

    public function __construct(string $modelDir)
    {
        $this->dir = rtrim($modelDir, '/\\');
        $this->meta = $this->readJson($this->dir . '/meta.json');
    }

    /** @return array<string,mixed> */
    private function readJson(string $path): array
    {
        $raw = @file_get_contents($path);
        if ($raw === false) {
            throw new RuntimeException("Model file missing: " . basename($path));
        }
        return json_decode($raw, true, 512, JSON_THROW_ON_ERROR);
    }

    /** @return string[] */
    public function features(): array { return $this->meta['features']; }
    public function task(): string { return $this->meta['task']; }

    /** Range / category checks. Returns an error message or null. */
    public function validate(array $data): ?string
    {
        foreach ($this->meta['features'] as $name) {
            $spec = $this->meta['schema'][$name] ?? null;
            if ($spec === null) {
                continue;
            }
            $value = $data[$name];
            if ($spec['kind'] === 'number') {
                if (!is_int($value) && !is_float($value)) {
                    return "$name must be a number";
                }
                if ($value < $spec['min'] || $value > $spec['max']) {
                    return "$name must be between {$spec['min']} and {$spec['max']}";
                }
            } else {
                $ok = (is_int($value) || is_string($value))
                    && in_array((string)$value, $spec['options'], true);
                if (!$ok) {
                    $opts = implode(', ', array_map(fn($o) => "'$o'", $spec['options']));
                    return "$name must be one of [$opts]";
                }
            }
        }
        return null;
    }

    /**
     * Raw form values -> the 50 standardized model inputs, in training order,
     * each rounded to float32 exactly as scikit-learn does before tree traversal.
     *
     * @return float[]
     */
    private function transform(array $d): array
    {
        $p = $this->meta['prep'];
        $v = [];
        foreach ($p['raw_numeric'] as $n) {
            $v[$n] = (float)$d[$n];
        }
        $h = $v['Horizontal_Distance_To_Hydrology'];
        $z = $v['Vertical_Distance_To_Hydrology'];
        $v['Distance_To_Hydrology'] = sqrt($h * $h + $z * $z);
        $v['Hillshade_Mean'] = (($v['Hillshade_9am'] + $v['Hillshade_Noon']) + $v['Hillshade_3pm']) / 3.0;

        $x = [];
        foreach ($p['scaled_numeric'] as $n) {
            [$mean, $scale] = $p['scaler'][$n];
            $x[] = ($v[$n] - $mean) / $scale;
        }
        $wild = (int)$d['Wilderness_Area'];
        foreach ($p['wilderness_onehot'] as $i) {
            $x[] = $wild === $i ? 1.0 : 0.0;
        }
        $soil = (int)$d['Soil_Type'];
        foreach ($p['soil_onehot'] as $i) {
            $x[] = $soil === $i ? 1.0 : 0.0;
        }
        foreach ($x as $i => $val) {
            $x[$i] = unpack('g', pack('g', $val))[1];   // float64 -> float32 -> float64
        }
        return $x;
    }

    /** @return array<string,mixed> */
    public function predict(array $data): array
    {
        if ($this->forest === null) {
            $this->forest = json_decode(
                (string)file_get_contents($this->dir . '/forest.json'),
                true, 512, JSON_THROW_ON_ERROR
            );
        }
        $x = $this->transform($data);
        $classes = $this->meta['classes'];
        $k = count($classes);
        $sum = array_fill(0, $k, 0.0);

        foreach ($this->forest as $t) {
            $l = $t['l']; $r = $t['r']; $f = $t['f']; $thr = $t['t'];
            $node = 0;
            while ($l[$node] !== -1) {
                $node = ($x[$f[$node]] <= $thr[$node]) ? $l[$node] : $r[$node];
            }
            $leaf = $t['p'][$r[$node]];
            for ($c = 0; $c < $k; $c++) {
                $sum[$c] += $leaf[$c];
            }
        }
        $n = count($this->forest);
        $best = 0;
        for ($c = 0; $c < $k; $c++) {
            $sum[$c] /= $n;
            if ($sum[$c] > $sum[$best]) {
                $best = $c;
            }
        }
        $pred = $classes[$best];
        $names = $this->meta['class_names'];
        return [
            'prediction'    => $pred,
            'task'          => $this->meta['task'],
            'label'         => $names[(string)$pred] ?? (string)$pred,
            'disclaimer'    => 'Research/teaching prototype only.',
            'probabilities' => $sum,
            'classes'       => $classes,
            'class_labels'  => array_map(fn($c) => $names[(string)$c] ?? (string)$c, $classes),
        ];
    }
}
