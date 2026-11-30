package cn.trustledger.platform.api;

import cn.trustledger.platform.domain.Problem;
import java.util.UUID;
import org.slf4j.*;
import org.springframework.dao.*;
import org.springframework.http.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public class Errors {
  private static final Logger LOG = LoggerFactory.getLogger(Errors.class);

  @ExceptionHandler(Problem.class)
  ResponseEntity<ProblemDetail> known(Problem e) {
    return response(e.status, e.getMessage(), null);
  }

  @ExceptionHandler({IllegalArgumentException.class, MethodArgumentNotValidException.class})
  ResponseEntity<ProblemDetail> input(Exception e) {
    return response(
        400, e instanceof MethodArgumentNotValidException ? "请检查必填字段和格式" : e.getMessage(), null);
  }

  @ExceptionHandler({
    org.springframework.http.converter.HttpMessageNotReadableException.class,
    org.springframework.web.bind.MissingServletRequestParameterException.class
  })
  ResponseEntity<ProblemDetail> malformed(Exception e) {
    return response(400, "请求内容或参数格式无效", null);
  }

  @ExceptionHandler(org.springframework.web.multipart.MaxUploadSizeExceededException.class)
  ResponseEntity<ProblemDetail> tooLarge(Exception e) {
    return response(413, "上传文件超过32MB限制", null);
  }

  @ExceptionHandler(DataIntegrityViolationException.class)
  ResponseEntity<ProblemDetail> conflict(Exception e) {
    return response(409, "记录冲突或该操作已经提交", null);
  }

  @ExceptionHandler(Exception.class)
  ResponseEntity<ProblemDetail> unknown(Exception e) {
    String id = UUID.randomUUID().toString();
    LOG.error("Request {} failed", id, e);
    return response(500, "操作未完成，请使用跟踪编号查看本机日志", id);
  }

  private ResponseEntity<ProblemDetail> response(int s, String d, String id) {
    ProblemDetail p = ProblemDetail.forStatusAndDetail(HttpStatusCode.valueOf(s), d);
    if (id != null) p.setProperty("traceId", id);
    return ResponseEntity.status(s).contentType(MediaType.APPLICATION_PROBLEM_JSON).body(p);
  }
}
